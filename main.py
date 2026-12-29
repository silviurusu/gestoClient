import json
import os
import sys, getopt
import datetime
import util
from winmentor import WinMentor, LunaInchisa, GestiuneLipsa
from datetime import timedelta
import logging.config
from configparser import ConfigParser, NoOptionError
from util import send_email
import django
import decorators
import settings
import maintenance
from decimal import Decimal
from pywintypes import com_error


def anuntaLunaInchisa(e):
    """Clientul afla o data pe zi ca luna e inchisa; documentele raman de transmis."""
    logger.info(e)
    subject = f"Luna {e.luna} inchisa in WinMentor la {e.companyName}"
    if util.report_problem(subject, str(e), hours=24):
        send_email(subject, str(e), toEmails=util.getCfgVal("client", "notificationEmails"), location=False)


def anuntaGestiuneLipsa(e):
    """Mail o data pe zi; documentul ramane de transmis pana apare gestiunea in WinMentor."""
    logger.info(e)
    if util.report_problem(e.subject, e.body, hours=24, verify_text=False):
        send_email(e.subject, e.body)


@decorators.time_log
def generateWorkOrders(baseURL, branch, date):
    url = baseURL + "/products/summary/?"
    url += "type=sale"
    verify=False # only for workOrders
    if verify:
        url += "&verify=1"

    url += "&winMentor=1"
    # url += "&excludeListVal=0"
    url += "&excludeCodes=1,2"

    # add workOrders for the previous day
    dateEnd = date - timedelta(days = 1)
    dateBegin = dateEnd.replace(hour=0, minute=0, second=0)

    url += "&dateBegin={}".format(util.getTimestamp(dateBegin))
    url += "&dateEnd={}".format(util.getTimestamp(dateEnd))

    logger.debug(url)
    logger.debug("dateBegin: {}".format(dateBegin.strftime("%Y-%m-%d %H:%M:%S")))
    logger.debug("dateEnd: {}".format(dateEnd.strftime("%Y-%m-%d %H:%M:%S")))

    retJSON = None
    token = tokens[branch]
    logger.debug("token: {}".format(token))

    r = util.SESSION.get(url, headers={'GESTOTOKEN': token})

    if r.status_code != 200:
        logger.error("Gesto request failed: %d, %s", r.status_code, r.text)
        logger.error("Gesto request url: {}", url)

        1/0
    else:
        retJSON = r.json()

        if retJSON["verify"] in ["success", "no verify requested", ]:
            # email is sent from Gesto if there is any problem
            try:
                winmentor.addWorkOrders(retJSON)
            except LunaInchisa as e:
                anuntaLunaInchisa(e)
            except GestiuneLipsa as e:
                anuntaGestiuneLipsa(e)



def adaugaMonetare(monetare):
    """Monetarele unei gestiuni, cate unul pe POS; refuzurile WinMentor ajung intr-un singur mail.

    True daca au intrat toate."""
    erori = []
    try:
        results = [winmentor.addMonetare(monetar, erori) for monetar in monetare]
    finally:
        # si cand un monetar urmator crapa, erorile celor dinainte trebuie sa ajunga la om
        if erori:
            # sortate: Gesto dedubleaza si pe corp
            zi = datetime.datetime.fromtimestamp(monetare[0]["dateBegin"])
            subject = f'Eroare export monetar {monetare[0]["branch"]} din {zi:%d.%m.%Y} la {winmentor.companyName}'
            util.report_problem(subject, "\n".join(sorted(erori)), hours=2)

    return all(results)


@decorators.time_log
def generateMonetare(baseURL, branch, date, verify=False):
    company = winmentor.companyName
    logger.info("Generate monetare for {}, {}".format(branch, tokens[branch]))

    url = baseURL + "/products/summary/?"
    url += "type=sale"

    if verify:
        url += "&verify=1"

    url += "&winMentor=1"
    url += "&excludeOpVal=0"

    if company in ["CARMIC IMPEX SRL", "CARMIC 2 S.R.L.",]:
        url += "&cumulate_poses=0"

    # url += "&excludeCodes=1,2"
    # url += "&excludeNoStock=1"

    # add monetare for the previous day
    dateEnd = date - timedelta(days = 1)
    dateBegin = dateEnd.replace(hour=0, minute=0, second=0)

    url += "&dateBegin={}".format(util.getTimestamp(dateBegin))
    url += "&dateEnd={}".format(util.getTimestamp(dateEnd))

    logger.debug(url)
    logger.debug("dateBegin: {}".format(dateBegin.strftime("%Y-%m-%d %H:%M:%S")))
    logger.debug("dateEnd: {}".format(dateEnd.strftime("%Y-%m-%d %H:%M:%S")))

    retJSON = None
    token = tokens[branch]
    r = util.SESSION.get(url, headers={'GESTOTOKEN': token})

    if r.status_code != 200:
        logger.error("Gesto request failed: %d, %s", r.status_code, r.text)
        logger.error("Gesto request url: {}", url)
        logger.error("Gesto request token: {}", token)
        1/0
    else:
        retJSON = r.json()
        # logger.debug(retJSON)

        # email is sent from Gesto if there is any problem
        if isinstance(retJSON, dict):
            if not verify or retJSON["verify"] == "success":
                adaugaMonetare([retJSON])
        elif isinstance(retJSON, list):
            adaugaMonetare([monetar for monetar in retJSON
                            if not verify or monetar["verify"] == "success"])


@decorators.time_log
def getExportedDeliveryNotes(baseURL, startDate, endDate):
    operationType = "reception,receptionImported"
    url = baseURL + "/operations/?"
    url += "&type=" + operationType

    url += "&dateBegin={}".format(util.getTimestamp(startDate - timedelta(days = 1)))
    url += "&dateEnd={}".format(util.getTimestamp(endDate))

    url += "&returnFields=relatedDocumentNo,itemsCount,value,type,documentNo,documentDate,simbolWinMentorDeliveryNote"

    source_name = util.getCfgVal("deliveryNote", "source_name")
    if source_name not in [None, "", ]:
        url += "&source_name={}".format(source_name)

    token = util.getCfgVal("winmentor", "companyToken")
    logger.debug("Gesto request token: {}".format(token))

    urlPage = url + "&pageSize=1"
    logger.info(urlPage)

    r = util.SESSION.get(urlPage, headers={'GESTOTOKEN': token})

    ret = {}

    if r.status_code != 200:
        logger.error("Gesto request failed: %d, %s", r.status_code, r.text)
        1/0
    else:
        retJSON = r.json()
        util.log_json(retJSON)

        totalRecords = retJSON["range"]["totalRecords"]
        logger.info("{} {}".format(totalRecords, operationType))

        if totalRecords != 0:
            pageSize = 500
            pagesCount = int((totalRecords + pageSize - 1) / pageSize)

            for ctr in range(1, pagesCount + 1):
                urlPage = url + "&pageSize="+str(pageSize)
                urlPage += "&page="+str(ctr)
                logger.debug("{}, {}, {}".format(ctr, pagesCount, urlPage))

                r = util.SESSION.get(urlPage, headers={'GESTOTOKEN': token})
                retJSON = r.json()

                tot = len(retJSON["data"])
                for ctr2, op in enumerate(retJSON["data"], start=1):
                    logger.debug("{}, {}, {}".format(ctr2, tot, op["id"]))
                    if "itemsCount" in op and op["itemsCount"] == 0:
                        logger.info("No product on this operation")
                        continue

                    op["value"] = Decimal("{:.2f}".format(op["value"]))

                    ret[op["relatedDocumentNo"]] = op

    util.log_json(ret)

    return ret


@decorators.time_log
def importAvize(baseURL, date):
    exported_delivery_notes = getExportedDeliveryNotes(baseURL, date, date)

    deliveryNotes = winmentor.getTransferuri(date)

    company = winmentor.companyName

    opStr = {
        "version": "1.0",
        "type": "reception",
        "company": company,
    }

    hour = util.getCfgVal("deliveryNote", "hour", "int")

    winMentorDocumentNos = []

    for (source, val1) in deliveryNotes.items():
        opStr["source"] = {
                            "name": winmentor.getGestiuneName(source),
                            "type": "company",
                            "winMentorcode": source,
                        }
        for (date, val2) in val1.items():
            date = [int(x) for x in date.split(".")]
            date = datetime.datetime(date[2], date[1], date[0])
            # logger.info(date)
            # logger.info(type(date))

            operationDate = datetime.datetime.now()
            opStr["operationDate"] = util.getTimestamp(operationDate)
            opStr["operationDateHuman"] = operationDate.strftime("%d/%m/%Y %H:%M:%S")

            if operationDate.day == date.day \
            and operationDate.month == date.month \
            and operationDate.year == date.year:
                documentDate = operationDate
            else:
                documentDate = date.replace(hour=hour)

            for (destination, val3) in val2.items():
                if company in ["SC Pan Partener Spedition Arg SRL"]:
                    dest_name = destination
                else:
                    dest_name = winmentor.getGestiuneName(destination)

                opStr["destination"] = {
                            "name": dest_name,
                            "type": "warehouse",
                            "winMentorcode": destination,
                        }

                for (documentNo, val4) in val3.items():
                    opStr.pop('documentNo', None)
                    opStr.pop('relatedDocumentNo', None)
                    opStr.pop('items', None)
                    opStr.pop('confirmed', None)
                    opStr.pop('operation_id', None)
                    opStr.pop('documentDate', None)
                    opStr.pop('documentDateHuman', None)

                    winMentorDocumentNos.append(documentNo)
                    opStr["documentDate"] = util.getTimestamp(documentDate)
                    opStr["documentDateHuman"] = documentDate.strftime("%d/%m/%Y %H:%M:%S")

                    if documentNo in exported_delivery_notes:
                        exported_document = exported_delivery_notes[documentNo]
                        # exp_val = Decimal("{:.2f}".format(exported_document["value"]))
                        exp_val = exported_document["value"]
                        # val4_val = Decimal("{:.3f}".format(val4["value"])).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
                        val4_val = val4["value"]

                        logger.info("count: {} - {}, value: {} - {}, date: {} - {}, destination: {} - {}".format(
                                                            exported_document["itemsCount"],
                                                            len(val4["items"]),
                                                            exp_val,
                                                            val4_val,
                                                            datetime.datetime.fromtimestamp(exported_document["documentDate"], datetime.UTC).date(),
                                                            documentDate.date(),
                                                            destination,
                                                            exported_document["simbolWinMentorDeliveryNote"]
                                                            ))

                        if destination == exported_document["simbolWinMentorDeliveryNote"] \
                        and datetime.datetime.fromtimestamp(exported_document["documentDate"], datetime.UTC).date() == documentDate.date()\
                        and exported_document["itemsCount"] == len(val4["items"]) \
                        and exp_val == val4_val:
                            logger.info("Receptia {} exista".format(documentNo))
                            continue
                        else:
                            if company in ["SC Pan Partener Spedition Arg SRL"]:
                                if exported_document["type"] == "reception":
                                    opStr["confirmed"] = True

                            if abs(exp_val-val4_val) < 1:
                                msg = f"Receptia {documentNo} a fost modificata - {company}"

                                if util.report_problem(msg, msg, hours=24, emails=["rusu.silviu@gmail.com", ]):
                                    send_email(msg, msg, toEmails=util.getCfgVal("client", "notificationEmails"), location=False)

                                continue

                            logger.info("Receptia {} a fost modificata".format(documentNo))
                            logger.info("gesto-wm ... count: {} - {}, value: {} - {}, date: {} - {}, destination: {} - {}".format(
                                                            exported_document["itemsCount"],
                                                            len(val4["items"]),
                                                            exp_val,
                                                            val4_val,
                                                            datetime.datetime.fromtimestamp(exported_document["documentDate"], datetime.UTC).date(),
                                                            documentDate.date(),
                                                            destination,
                                                            exported_document["simbolWinMentorDeliveryNote"]
                                                            ))

                            opStr["operation_id"] = exported_document["id"]
                            opStr["documentNo"] = exported_document["documentNo"]

                    else:
                        logger.info("Receptia {} nu exista".format(documentNo))

                    opStr["relatedDocumentNo"] = documentNo
                    opStr["items"] = []

                    for item in val4["items"]:
                        opStr["items"].append(item)

                    util.log_json(opStr)

                    opStrText = json.dumps(opStr, default=util.defaultJSON)

                    r = util.SESSION.post(baseURL+"/importOperation/", data = opStrText)
                    logger.info("Gesto response: %d, %s", r.status_code, r.text)
                    if r.status_code != 200:
                        # de obicei un magazin fara corespondent in Gesto; celelalte transferuri merg
                        # mai departe, iar acesta se reincearca la fiecare rulare
                        logger.error("Gesto request failed: %d, %s", r.status_code, r.text)
                        subject = f"Transferul {documentNo} catre {destination} nu intra in Gesto la {company}"
                        msg = f"Gesto a raspuns {r.status_code}: {r.text}"
                        if util.report_problem(subject, msg, hours=24):
                            send_email(subject, msg, location=False)

                    # 1/0
                opStr.pop('destination', None)
        opStr.pop('source', None)


@decorators.time_log
def getGestoDocuments(baseURL, branch, operationType, excludeCUI=None, endDate = None, daysDelta = 7):
    """
    @param branch: Gesto branch used for request
    @tparam [datetime] startDate: first day of request, defaults to today
    @tparam [numeric] daysDelta: request for how many days, defaults to 7
    @return processed json if successfull, None otherwise

    """

    logger.info("Getting receptie from Gesto for {}, {}".format(branch, tokens[branch]))
    if endDate is None:
        endDate = datetime.datetime.today()
        endDate = endDate.replace(hour=23, minute=59, second=59)

    startDate = (endDate - timedelta(days = daysDelta)).replace(hour=0, minute=0, second=0)
    start = datetime.datetime.strptime("2023-09-29", "%Y-%m-%d")
    branchStartDate = datetime.datetime.strptime(util.getCfgVal("receptionsStartDate", branch), "%Y-%m-%d")
    logger.debug("startDate: {}".format(branchStartDate))
    startDate = max([startDate, branchStartDate])

    logger.debug("startDate: {}".format(startDate))
    logger.debug("endDate: {}".format(endDate))

    url = baseURL + "/operations?"
    url += "&type="+operationType
    if startDate is not None:
        startDate = util.getTimestamp(startDate)
        url += "&dateBegin="+str(startDate)
    if endDate is not None:
        endDate = util.getTimestamp(endDate)
        url += "&dateEnd="+str(endDate)

    if excludeCUI is not None:
        url += "&excludeCUI="+str(excludeCUI)

    url += "&winMentor="+str(1)

    urlCount = url + "&pageSize="+str(1)
    urlCount += "&page="+str(1)
    logger.debug(url)
    logger.debug("startDate: {}".format(datetime.datetime.fromtimestamp(startDate, datetime.UTC)))
    logger.debug("endDate: {}".format(datetime.datetime.fromtimestamp(endDate, datetime.UTC)))

    retJSON = None
    token = tokens[branch]
    r = util.SESSION.get(urlCount, headers={'GESTOTOKEN': token})

    if r.status_code != 200:
        logger.error("Gesto request failed: %d, %s", r.status_code, r.text)
    else:
        retJSON = r.json()
        # logger.debug("\n%s",
        #         json.dumps(
        #             retJSON,
        #             sort_keys=True,
        #             indent=4,
        #             separators=(',', ': '),
        #             default=util.defaultJSON
        #             )
        #         )

        totalRecords = retJSON["range"]["totalRecords"]
        if totalRecords == 0:
            logger.info("{} {}".format(totalRecords, operationType))
            return

        if retJSON["data"][0]["simbolWinMentorReception"] in [None, "nil",]:
            txtMail = "Locatia {} nu are setat un simbol pentru WinMentor".format(retJSON["data"][0]["destination"]["name"])

            send_email(
                    subject = txtMail,
                    msg = txtMail
                    )

            return

        totalRecords = retJSON["range"]["totalRecords"]
        logger.info("{} {}".format(totalRecords, operationType))

        pageSize = 10
        pagesCount = int((totalRecords + pageSize - 1) / pageSize)
        print("pagesCount: {}".format(pagesCount))

        for ctr in range(1, pagesCount + 1):
            urlPage = url + "&pageSize="+str(pageSize)
            urlPage += "&page="+str(ctr)
            logger.debug("{}, {}, {}".format(ctr, pagesCount, urlPage))

            r = util.SESSION.get(urlPage, headers={'GESTOTOKEN': token})
            retJSON = r.json()
            # logger.debug("\n%s",
            #         json.dumps(
            #             retJSON,
            #             sort_keys=True,
            #             indent=4,
            #             separators=(',', ': '),
            #             default=util.defaultJSON
            #             )
            #         )

            tot = len(retJSON["data"])
            for ctr2, op in enumerate(retJSON["data"], start=1):
                logger.debug("{}, {}, {}".format(ctr2, tot, op["id"]))

                # gestoData = retJSON["data"]
                if operationType == "reception":
                    # Get partener from gesto
                    gestoPartener = util.fixupCUI(op["source"]["code"])
                    logger.info("gestoPartener = {}".format(gestoPartener))
                    winmentor.addReception(op)

                # if ctr2==2:
                #     1/0


@decorators.time_log
def getGestoDocumentsMarkedForWinMentorExport(baseURL, branches):
    """
    @param branches: Gesto branches ale firmei curente
    """

    logger.info("Getting all operations marked for WinMentorExport")
    url = baseURL + "/operations/?"
    url += "&markedForWinMentorExport=1"
    url += "&onlyKeepStockProducts=1"
    url += util.branches_query(branches)
    logger.debug(url)

    token = util.getCfgVal("winmentor", "companyToken")
    logger.debug("Gesto request token: {}".format(token))

    r = util.SESSION.get(url, headers={'GESTOTOKEN': token})

    if r.status_code != 200:
        logger.error("Gesto request failed: %d, %s", r.status_code, r.text)
    else:
        retJSON = r.json()
        util.log_json(retJSON)

        totalRecords = retJSON["range"]["totalRecords"]
        logger.info("{} operations".format(totalRecords))
        if totalRecords == 0:
            return

        totalRecords = retJSON["range"]["totalRecords"]
        logger.info("{} operations".format(totalRecords))

        for ctr, op in enumerate(retJSON["data"], start=1):
            # if op["type"] in  ["reception", "return"]:
            #     continue

            logger.debug("{}, {}, {}".format(ctr, totalRecords, op["id"]))

            # la avize gestiunea de intrare e a destinatiei, nu a locatiei care trimite
            if op["type"] != "deliveryNote" \
            and op["simbolWinMentorReception"] in [None, "nil",]:
                txtMail = f'Locatia {op["branch"]} nu are setat campul simbolWinMentorReception'

                send_email(
                        subject = txtMail,
                        msg = txtMail
                        )

                continue

            is_exported_OK = False

            opDate = datetime.datetime.fromtimestamp(op["documentDate"], datetime.UTC)

            # winmentor.setLunaLucru(opDate.year, opDate.month)

            try:
                if op["type"] == "reception":
                    # Get partener from gesto
                    logger.info(f'{op["source"]}')
                    gestoPartener = util.fixupCUI(op["source"]["code"])
                    if gestoPartener == '':
                        gestoPartener = util.fixupCUI(op["source"]["ro"])

                    logger.info("gestoPartener = {}".format(gestoPartener))

                    # op["items"] = op["items"]
                    if int(gestoPartener) > 1500 \
                    or int(gestoPartener) < 0:
                        is_exported_OK = winmentor.addReception(op)
                    else:
                        is_exported_OK = winmentor.addWorkOrderFromOperation(op)
                elif op["type"] == "deliveryNote":
                    try:
                        is_exported_OK = winmentor.addTransferDinAviz(op)
                    except LunaInchisa as e:
                        # ramane marcat; reincercam la urmatorul run
                        anuntaLunaInchisa(e)
                elif op["type"] == "supplyOrder":
                    if not op["products_missing_category"]:
                        is_exported_OK = winmentor.addSupplyOrder(op)
                elif op["type"] in ["return", "notaConstatareDiferente"]:
                    is_exported_OK = winmentor.addWorkOrderFromOperation(op)
                elif op["type"] in ["scrap"]:
                    try:
                        if winmentor.companyName == "SC Pan Partener Spedition Arg SRL":
                            # la ei rebutul ramane diminuare de stoc, nu bon de consum
                            is_exported_OK = winmentor.addNotaModificareStoc(op)
                        else:
                            is_exported_OK = winmentor.addBonConsumFromScrap(op)
                    except LunaInchisa as e:
                        # ramane marcat; reincercam la urmatorul run
                        anuntaLunaInchisa(e)
                elif op["type"] in ["productPriceChange",]:
                    is_exported_OK = winmentor.addModificarePret(op)
                elif op["type"] == "NotaReglareStoc":
                    items_qty_plus = []
                    items_qty_minus = []
                    for item in op["items"]:
                        if item["qty"] > 0:
                            items_qty_plus.append(item)
                        elif item["qty"] < 0:
                            items_qty_minus.append(item)

                    try:
                        op["items"] = items_qty_minus
                        is_exported_OK_diminuare = winmentor.addNotaModificareStoc(op)
                        op["items"] = items_qty_plus
                        is_exported_OK_marire = winmentor.addNotaModificareStoc(op, "Marire")

                        if all([is_exported_OK_diminuare, is_exported_OK_marire]):
                            is_exported_OK = True
                    except LunaInchisa as e:
                        # ramane marcat; reincercam la urmatorul run
                        anuntaLunaInchisa(e)
                else:
                    logger.info(f'!!! {op["type"]} - nu se exporta !!!')
            except GestiuneLipsa as e:
                # ramane marcat; ceilalte documente merg mai departe
                anuntaGestiuneLipsa(e)
                continue


            if is_exported_OK:
                url = baseURL + "/operations/{}/exportedWinMentor/".format(op["id"])
                r = util.SESSION.put(url, headers={'GESTOTOKEN': token})
                logger.info("%s %s", r, r.text)

            # if ctr==1:
            #     1/0


@decorators.time_log
def getExportWinMentorData(branches):
    baseURL = util.getCfgVal("gesto", "url")
    token = util.getCfgVal("winmentor", "companyToken")

    while True:
        # until no other exported report exists
        url = baseURL + "/report/exportWinMentorData/?" + util.branches_query(branches)
        logger.info(url)

        r = util.SESSION.get(url, headers={'GESTOTOKEN': token})

        if r.status_code != 200:
            logger.error("Gesto request failed: %d, %s", r.status_code, r.text)
            break
        else:
            retJSON = r.json()
            util.log_json(retJSON)

            if retJSON["report_id"] is not None:
                try:
                    if isinstance(retJSON["report_data"], list):
                        # doar monetarele pot veni ca lista, cate unul pe POS;
                        # le adaug pe toate si raportul e reusit doar daca toate au reusit
                        ret = adaugaMonetare(retJSON["report_data"])
                    elif retJSON["report_data"]["data"] == "monetare":
                        ret = adaugaMonetare([retJSON["report_data"]])
                    elif retJSON["report_data"]["data"] == "intrari_din_productie":
                        report_data = retJSON["report_data"]

                        logger.info("verify: {}".format(report_data["verify"]))
                        if report_data["verify"] in ["no verify requested", "success", ]:
                            # email is sent from Gesto if there is any problem
                            ret = winmentor.addIntrariDinProductie(report_data)
                        # elif report_data["verify"] == "No Vectron data":
                        #     ret = True
                        else:
                            ret = False
                    elif retJSON["report_data"]["data"] == "transferuri":
                        report_data = retJSON["report_data"]

                        logger.info("verify: {}".format(report_data["verify"]))
                        if report_data["verify"] in ["no verify requested", "success", ]:
                            # email is sent from Gesto if there is any problem
                            ret = winmentor.addWorkOrders(report_data)
                        # elif report_data["verify"] == "No Vectron data":
                        #     ret = True
                        else:
                            ret = False
                    elif retJSON["report_data"]["data"] == "bonuri_de_consum":
                        ret = winmentor.addProductSummary(retJSON["report_data"])
                    else:
                        1/0
                except LunaInchisa as e:
                    # nu marcam raportul, ramane de transmis; reincercam la urmatorul run
                    anuntaLunaInchisa(e)
                    break
                except GestiuneLipsa as e:
                    anuntaGestiuneLipsa(e)
                    break

                logger.info("ret: {}".format(ret))

                if ret:
                    # success
                    url = baseURL + "/report/exportWinMentorData/{}/exportedWinMentor/".format(retJSON["report_id"])
                    r = util.SESSION.put(url, headers={'GESTOTOKEN': token})
                    logger.info(r)
                else:
                    url = baseURL + "/report/exportWinMentorData/{}/exportProblems/".format(retJSON["report_id"])
                    r = util.SESSION.put(url, headers={'GESTOTOKEN': token})
                    logger.info(r)

                if retJSON["remaining_reports"] == 0:
                    logger.info("No more reports to export")
                    break
            else:
                logger.info("report id is null")
                break


def cleanId(name):
    """ Remove spaces and convert a id/name to smallcase, to avoid
    user insert format problems. Example: "31 Vlaicu", "31Vlaicu" all
    convert to "31vlaicu"

    """
    return "".join(name.lower().split())


@decorators.time_log
def main():
    global logger, tokens, winmentor

    try:
        logger = None
        winmentor = None
        # firma din bucla, pentru subiectul alertei: daca pica WinMentor(...), winmentor e
        # inca None sau, mai rau, tine firma anterioara
        company = None

        # Set DJANGO for email support
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "settings")
        django.setup()

        # Get Script settings
        cfg = ConfigParser()
        cfg.optionxform = str
        cfg.read_file(open('config_local.ini'))

        cli_branches = None

        # Get date to use for Unit Test
        try:
            workdate = datetime.datetime.strptime(util.getCfgVal("_UT_", "workdate"), "%Y-%m-%d")
        except NoOptionError as e:
            workdate = datetime.datetime.today()

        doExportReceptions = util.getCfgVal("gesto", "exportReceptions", "bool")
        doGenerateWorkOrders = util.getCfgVal("gesto", "generateWorkOrders", "bool")
        doGenerateMonetare = util.getCfgVal("gesto", "generateMonetare", "bool")
        doImportAvize = util.getCfgVal("gesto", "importAvize", "bool")

        markedForWinMentorExport = False
        exportWinMentorData = False

        do_verify_last_run_finished = False
        do_delete_old_trace_files = False

        # --days-ago inseamna acelasi lucru pe ambele cai pe care e citit - cu cate zile in
        # urma se merge - dar fiecare isi pune alt implicit cand orarul nu-l da: mentenanta
        # sterge trace-urile mai vechi de 100 de zile, importul ia doar ziua ceruta
        days_ago = None

        usage = '{} --exportReceptions=<> --generateWorkOrders=<> --generateMonetare=<> --importAvize=<> --branches=<> --workDate=<YYYY-MM-DD> --verify-last-run-finished=<> --delete-old-trace-files=<> --days-ago=<>'.format(sys.argv[0])

        try:
            opts, args = getopt.getopt(sys.argv[1:],"h",["exportReceptions=",
                                     "generateWorkOrders=",
                                     "generateMonetare=",
                                     "importAvize=",
                                     "branches=",
                                     "exportWinMentorData=",
                                     "markedForWinMentorExport=",
                                     "workDate=",
                                     "verify-last-run-finished=",
                                     "delete-old-trace-files=",
                                     "days-ago="
                                    ])

        except getopt.GetoptError:
            print(usage)
            sys.exit(settings.EXIT_ERROR)

        for opt, arg in opts:
            if opt == '-h':
                print(usage)
                sys.exit()
            elif opt in ("--exportReceptions"):
                doExportReceptions = bool(int(arg))
            elif opt in ("--generateWorkOrders"):
                doGenerateWorkOrders = bool(int(arg))
            elif opt in ("--generateMonetare"):
                doGenerateMonetare = bool(int(arg))
            elif opt in ("--importAvize"):
                doImportAvize = bool(int(arg))
            elif opt in ("--branches"):
                cli_branches = [x.strip().replace("_", " ") for x in arg.split(",")]
            elif opt in ("--markedForWinMentorExport"):
                markedForWinMentorExport = bool(int(arg))
            elif opt in ("--exportWinMentorData"):
                exportWinMentorData = bool(int(arg))
            elif opt in ("--workDate"):
                try:
                    workdate = datetime.datetime.strptime(arg, "%Y-%m-%d")
                except NoOptionError as e:
                    pass
            elif opt in ("--verify-last-run-finished"):
                do_verify_last_run_finished = bool(int(arg))
            elif opt in ("--delete-old-trace-files"):
                do_delete_old_trace_files = bool(int(arg))
            elif opt in ("--days-ago"):
                days_ago = int(arg)

        # Maintenance runs get their own log name so verify_last_run_finished skips them
        is_maintenance = do_verify_last_run_finished or do_delete_old_trace_files

        # Get logger
        util.setup_logging(log_details = settings.MAINTENANCE_LOG_DETAILS if is_maintenance else None)
        logger = logging.getLogger(name = __name__)

        logger.info(opts)
        logger.info(args)

        if do_delete_old_trace_files:
            maintenance.delete_old_trace_files(100 if days_ago is None else days_ago)
            return settings.EXIT_OK

        if do_verify_last_run_finished:
            maintenance.verify_last_run_finished()
            return settings.EXIT_OK

        start = datetime.datetime.now()

        # start = datetime.datetime.strptime("2023-09-25", "%Y-%m-%d")

        tokens = util.getTokens()

        # Connect to winmentor
        cwd = os.getcwd()
        logger.info("cwd: {}".format(cwd))


        logger.info( 'exportReceptions {}'.format(doExportReceptions))
        logger.info( 'generateWorkOrders {}'.format(doGenerateWorkOrders))
        logger.info( 'generateMonetare {}'.format(doGenerateMonetare))
        logger.info( 'importAvize {}'.format(doImportAvize))
        logger.info( 'cli_branches: {}'.format(cli_branches))

        logger.info( 'markedForWinMentorExport {}'.format(markedForWinMentorExport))
        logger.info( 'exportWinMentorData {}'.format(exportWinMentorData))

        daysDelta = util.getCfgVal("gesto", "daysDelta", "int")
        baseURL = util.getCfgVal("gesto", "url")

        logger.info("Using workdate: {}".format(workdate))

        # end of day
        endDate = workdate.replace(hour=23, minute=59, second=59)
        logger.info("Using end date: {}".format(endDate))

        # serverele ramase dintr-un run incheiat ar tine verificarea de mai jos aprinsa
        # la infinit, deci mai intai scapam de ele
        WinMentor.killOrphanDocImpServers()

        # o singura verificare per run, inainte de orice Dispatch(): in bucla per firma,
        # instanta WinMentor a firmei anterioare tine DocImpServer.exe in viata
        started_at = WinMentor.docImpServerStartedAt()

        if started_at is not None:
            # cat timp sta in bugetul rularii, DocImpServer face un import in curs, nu unul
            # intepenit: ne retragem si il lasam sa termine, fara sa alarmam pe nimeni
            now = datetime.datetime.now()
            timeout = util.run_timeout()
            running_for = (now - started_at).total_seconds()

            if running_for <= timeout:
                logger.info("DocImpServer ruleaza de {:.0f} s, sub pragul de {} s".format(running_for, timeout))

                return settings.EXIT_OK

            logger.info(settings.DOC_IMP_SERVER_RUNNING)

            # numele firmei intra in subiect: toate serverele scriu pe acelasi canal ntfy,
            # iar Gesto grupeaza problemele dupa el, deci trebuie sa ramana constant
            company_name = util.get_companies()[0]["companyName"]
            subject = f"{settings.DOC_IMP_SERVER_RUNNING} - {company_name}"
            body = util.doc_imp_server_status(started_at, now)

            # durata din corp se schimba la fiecare rulare, iar exportul ruleaza din 5 in 5
            # minute: dedublat si pe corp, fiecare raportare ar parea noua si ar notifica
            if util.report_problem(subject, body, hours=0.3, verify_text=False):
                util.send_push_notification(subject, body, True)

            return settings.EXIT_DOC_IMP_SERVER_RUNNING

        companies = util.expand_branches(util.get_companies(), tokens.keys())

        for company in companies:
            logger.info(f'{company=}')

            if cli_branches is not None:
                company["branches"] = cli_branches

            # serverul COM al firmei anterioare nu trebuie sa apuce si firma asta: doua
            # DocImpServer.exe deodata inseamna doua sanse de scurgere in loc de una
            if winmentor is not None:
                winmentor.close()

            winmentor = WinMentor(company=company, an=start.year, luna=start.month)
            if not winmentor:
                logger.error("Failed to get winmentor object")
                1/0

            branches = company["branches"]

            if markedForWinMentorExport or exportWinMentorData or doImportAvize:
                if markedForWinMentorExport:
                    logger.info( 'markedForWinMentorExport {}'.format(markedForWinMentorExport))
                    getGestoDocumentsMarkedForWinMentorExport(
                                    baseURL = baseURL,
                                    branches = branches,
                                )

                if exportWinMentorData:
                    logger.info( 'exportWinMentorData {}'.format(exportWinMentorData))
                    getExportWinMentorData(branches = branches)

                if doImportAvize:
                    # cate zile in urma merge importul; orarul cere mai multe o data pe ora,
                    # ca sa prinda ce a scapat cat timp WinMentor sau Gesto n-au raspuns
                    avize_days = 1 if days_ago is None else days_ago

                    logger.info(f'{avize_days=}')

                    for i in range(0, avize_days):
                        w_date = endDate - timedelta(days = i)

                        logger.info(f'{w_date=}')

                        importAvize(
                            baseURL = baseURL,
                            date = w_date,
                            )

            else:
                if doExportReceptions:
                    branches = util.filter_branches(cfg.options("receptionsStartDate"), company["branches"])
                    logger.info( 'branches: {}'.format(branches))

                    excludeCUI = util.getCfgVal("receptions", "excludeCUI")

                    for branch in branches:
                        getGestoDocuments(
                                baseURL = baseURL,
                                branch = branch,
                                operationType="reception",
                                excludeCUI=excludeCUI,
                                endDate = endDate,
                                daysDelta = daysDelta,
                                )

                if doGenerateMonetare:
                    if util.cfg_has_section("monetareCasa"):
                        branches = util.filter_branches(cfg.options("monetareCasa"), company["branches"])
                        logger.info( 'branches: {}'.format(branches))

                    for branch in branches:
                        generateMonetare(
                                baseURL = baseURL,
                                branch = branch,
                                date = endDate,
                                )

                if doGenerateWorkOrders:
                    if util.cfg_has_section("monetareCasa"):
                        branches = util.filter_branches(cfg.options("monetareCasa"), company["branches"])
                        logger.info( 'branches: {}'.format(branches))

                    for branch in branches:
                        generateWorkOrders(
                                baseURL = baseURL,
                                branch = branch,
                                date = endDate,
                                )

            # Send mail with new products and partners
            winmentor.sendNewProductsMail()
            winmentor.sendPartnersMail()
            winmentor.sendIncorrectWinMentorProductsMail()
            winmentor.sendCoduriDublateMail()

        return settings.EXIT_OK

    except com_error as e:
        exp_repr = repr(e)
        print(exp_repr)
        logger.info(exp_repr)

        util.newException(e, do_send_email=False)

        if e.hresult == -2147023170:
            # pywintypes.com_error: (-2147023170, 'The remote procedure call failed.', None, None)
            if logger is not None:
                logger.exception(exp_repr)
        else:
            company_name = company["companyName"] if company is not None else "firma necunoscuta"
            msg = f"Exceptie la {company_name}"

            if util.report_problem(msg, exp_repr, hours=1):
                send_email(msg, exp_repr)

    except Exception as e:
        print(repr(e))
        if logger is not None:
            logger.exception(repr(e))

        util.newException(e)

    finally:
        # ultima firma nu mai are cine s-o inchida in bucla, iar pe drumul cu exceptie
        # nici celelalte n-au apucat
        if winmentor is not None:
            winmentor.close()

    return settings.EXIT_ERROR


if __name__ == "__main__":
    exit_code = main()

    if exit_code == settings.EXIT_OK:
        logger.info(settings.TASK_FINISHED)

    sys.exit(exit_code)
