import json
import os
import sys, getopt
import datetime
import util
import settings
from winmentor import WinMentor
from datetime import datetime as dt, timedelta
import logging
from util import send_email
import inspect
from django.template import loader
import django
from decimal import Decimal
from django.utils.translation import ngettext
import decorators
import maintenance


@decorators.time_log
def generateWorkOrders(baseURL, branch, date, doVerify):
    # ajung in mentor in NT_G

    url = baseURL + "/products/summary/?"
    companyName = util.getCfgVal("winmentor", "companyName")
    if companyName == "Panemar morarit si panificatie SRL":
        url += "type=workOrder"
    else:
        if branch != "Sediu":
            logger.info("Only generate transfers for Sediu, not for {}".format(branch))
            return True

        url += "type=sale"
        url += "&excludeCodes=1,2"

    if branch == "29 Memo":
        doVerify = False

    if doVerify:
        url += "&verify=1"
    url += "&winMentor=1"
    url += "&excludeListVal=0"
    url += "&showInactivePoses=0"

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
    logger.debug("Gesto request token: {}".format(token))

    r = util.SESSION.get(url, headers={'GESTOTOKEN': token})

    if r.status_code != 200:
        logger.error("Gesto request failed: %d, %s", r.status_code, r.text)
        logger.error("Gesto request url: {}".format(url))
        1/0
    else:
        retJSON = r.json()

        logger.info("verify: {}".format(retJSON["verify"]))

        if not doVerify or retJSON["verify"] == "success":
            # email is sent from Gesto if there is any problem
            winmentor.addWorkOrders(retJSON)
            ret = True
        elif retJSON["verify"] == "No Vectron data":
            ret = True
        else:
            ret = False

    return ret

# NP_G
# productie - exectie - intrari din productie
@decorators.time_log
def generateIntrariDinProductie(baseURL, branch, date, doVerify):
    url = baseURL + "/products/summary/?"
    url += "type=workOrder"

    if branch == "29 Memo":
        doVerify = False

    if doVerify:
        url += "&verify=1"

    url += "&winMentor=1"
    url += "&excludeListVal=0"
    url += "&showInactivePoses=0"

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
    logger.debug("Gesto request token: {}".format(token))

    r = util.SESSION.get(url, headers={'GESTOTOKEN': token})

    if r.status_code != 200:
        logger.error("Gesto request failed: %d, %s", r.status_code, r.text)
        logger.error("Gesto request url: {}".format(url))
        1/0
    else:
        retJSON = r.json()

        logger.info("verify: {}".format(retJSON["verify"]))
        if not doVerify or retJSON["verify"] == "success":
            # email is sent from Gesto if there is any problem
            winmentor.addIntrariDinProductie(retJSON)
            ret = True
        elif retJSON["verify"] == "No Vectron data":
            ret = True
        else:
            ret = False

    return ret

# bonuri de consum
# BC_G
@decorators.time_log
def exportSummaryTransfers(baseURL, branch, date):
    url = baseURL + "/products/summary/?"
    url += "type=transfer"
    url += "&winMentor=1"
    url += "&excludeListVal=0"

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
    logger.debug("Gesto request token: {}".format(token))

    r = util.SESSION.get(url, headers={'GESTOTOKEN': token})

    if r.status_code != 200:
        logger.error("Gesto request failed: %d, %s", r.status_code, r.text)
        logger.error("Gesto request url: {}".format(url))
        1/0
    else:
        retJSON = r.json()
        winmentor.addProductSummary(retJSON, dateEnd)


@decorators.time_log
def exportSummaryBonDeConsum(baseURL, branch, date):
    url = baseURL + "/products/summary/?"
    url += "type=bon_de_consum"
    url += "&winMentor=1"
    url += "&codes_gte=5000"
    url += "&codes_lte=6000"

    # add BonDeConsum for the previous month
    dateEnd = (date.replace(day=1) - datetime.timedelta(days=1)).replace(hour=23, minute=59, second=59)
    dateBegin = dateEnd.replace(day=1, hour=0, minute=0, second=0)

    url += "&dateBegin={}".format(util.getTimestamp(dateBegin))
    url += "&dateEnd={}".format(util.getTimestamp(dateEnd))

    logger.debug(url)
    logger.debug("dateBegin: {}".format(dateBegin.strftime("%Y-%m-%d %H:%M:%S")))
    logger.debug("dateEnd: {}".format(dateEnd.strftime("%Y-%m-%d %H:%M:%S")))

    retJSON = None
    token = tokens[branch]
    logger.debug("Gesto request token: {}".format(token))

    r = util.SESSION.get(url, headers={'GESTOTOKEN': token})

    if r.status_code != 200:
        logger.error("Gesto request failed: %d, %s", r.status_code, r.text)
        logger.error("Gesto request url: {}".format(url))
        1/0
    else:
        retJSON = r.json()
        winmentor.addProductSummary(retJSON, dateEnd, monthly=True)


@decorators.time_log
def generateMonetare(baseURL, branch, date):
    logger.info("Generate monetare for {}, {}".format(branch, tokens[branch]))

    # add monetare for the previous day
    dateEnd = date - timedelta(days = 1)
    dateBegin = dateEnd.replace(hour=0, minute=0, second=0)

    sales_details = []

    companyName = util.getCfgVal("winmentor", "companyName")
    if companyName == "Panemar morarit si panificatie SRL":
        logger.info("endDate: {}".format(date))
        # adauga intai vanzarile facturate
        sales_details = getGestoDocuments(
                                baseURL = baseURL,
                                branch = branch,
                                operationType="sale",
                                endDate = dateEnd,
                                daysDelta = 1,
                                )

        if sales_details is not None and False in sales_details:
            # there are problems with the sale export
            return

    url = baseURL + "/products/summary/?"
    url += "type=sale"
    url += "&winMentor=1"
    url += "&excludeOpVal=0"

    url += "&dateBegin={}".format(util.getTimestamp(dateBegin))
    url += "&dateEnd={}".format(util.getTimestamp(dateEnd))

    logger.debug(url)
    logger.debug("dateBegin: {}".format(dateBegin.strftime("%Y-%m-%d %H:%M:%S")))
    logger.debug("dateEnd: {}".format(dateEnd.strftime("%Y-%m-%d %H:%M:%S")))

    retJSON = None
    token = tokens[branch]
    logger.debug("Gesto request token: {}".format(token))

    r = util.SESSION.get(url, headers={'GESTOTOKEN': token})

    if r.status_code != 200:
        logger.error("Gesto request failed: %d, %s", r.status_code, r.text)
        logger.error("Gesto request url: {}".format(url))
        1/0
    else:
        retJSON = r.json()
        winmentor.addMonetare(retJSON, sales_details)


@decorators.time_log
def getExportedDeliveryNotes(baseURL, startDate, endDate):
    operationType = "reception,receptionImported"
    url = baseURL + "/operations/?"
    url += "&type=" + operationType

    url += "&dateBegin={}".format(util.getTimestamp(startDate))
    url += "&dateEnd={}".format(util.getTimestamp(endDate))

    companyName = util.getCfgVal("winmentor", "companyName")
    if companyName == "Andalusia":
        url += "&returnFields=relatedDocumentNo,itemsCount,value,documentNo,documentDate,simbolWinMentorDeliveryNote"

    source_name = util.getCfgVal("deliveryNote", "source_name")
    destinations = util.getCfgVal("deliveryNote", "destinations")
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
                    logger.debug("{}, {}, {}, {}".format(ctr2, tot, op["id"], op["simbolWinMentorDeliveryNote"]))

                    # destinations neconfigurat ([""]) = nu filtra
                    if destinations != [''] and op["simbolWinMentorDeliveryNote"] not in destinations:
                        logger.info("{} not in {}".format(op["simbolWinMentorDeliveryNote"], destinations))
                        continue

                    if "itemsCount" in op and op["itemsCount"] == 0:
                        logger.info("No product on this operation")
                        continue

                    ret[op["relatedDocumentNo"]] = op

    util.log_json(ret.keys())

    return ret


@decorators.time_log()
def getExportedReceptions(baseURL, startDate, endDate):
    operationType = "reception,receptionImported"
    url = baseURL + "/operations/?"
    url += "&type=" + operationType
    # url += "&winMentor=1"

    url += "&dateBegin={}".format(util.getTimestamp(startDate))
    url += "&dateEnd={}".format(util.getTimestamp(endDate))

    companyName = util.getCfgVal("winmentor", "companyName")
    if companyName == "Andalusia":
        url += '&ignore_depozit=1'
        url += "&returnFields=relatedDocumentNo,itemsCount,value,documentNo,documentDate,simbolWinMentorDeliveryNote"

    destinations = util.getCfgVal("receptions", "destinations")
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
                    logger.debug("{}, {}, {}, {}".format(ctr2, tot, op["id"], op["simbolWinMentorDeliveryNote"]))

                    # destinations neconfigurat ([""]) = nu filtra
                    if destinations != [''] and op["simbolWinMentorDeliveryNote"] not in destinations:
                        logger.info("{} not in {}".format(op["simbolWinMentorDeliveryNote"], destinations))
                        continue

                    if "itemsCount" in op and op["itemsCount"] == 0:
                        logger.info("No product on this operation")
                        continue

                    ret[op["relatedDocumentNo"]] = op

    util.log_json(ret.keys())

    return ret


@decorators.time_log(print_args=False)
def needs_exporting(comanda, exported_receptions_notes):
    ret = False
    util.log_json(comanda)

    try:
        exported_op = exported_receptions_notes[comanda["documentNo"]]
        util.log_json(exported_op)

        exported_op["date"] = dt.fromtimestamp(exported_op["documentDate"], datetime.UTC).strftime("%d.%m.%Y")
        exported_op["destination"] = "Magazin {}".format(exported_op["branch"][:2])

        logger.info("{} - {},  {} - {}".format(comanda["date"], exported_op["date"], comanda["destination"], exported_op["destination"]))
        if comanda["date"] != exported_op["date"] \
        or comanda["destination"] != exported_op["destination"]:
            ret = True
        else:
            comanda_items = comanda["items"]
            exported_op_items = exported_op["items"]

            if len(comanda_items) != len(exported_op_items):
                ret = True
            else:
                comanda_items = sorted(comanda_items, key=lambda k: k['winMentorCode'])
                exported_op_items = sorted(exported_op_items, key=lambda k: k['name2'])

                for (i1, i2) in zip(comanda_items, exported_op_items):
                    if any([i1["winMentorCode"] != i2["name2"],
                            i1["qty"] != i2["qty"]]):
                        # i1["opPrice"] != i2["opPrice"]
                        # pretul se poate modifica in WinMentor si atunci se vor reprelua receptiile, in mod incorect
                        logger.info("i1: {}".format(i1))
                        logger.info("i2: {}".format(i2))
                        ret = True
                        break
    except KeyError:
        util.log_json("{} not exported".format(comanda["documentNo"]))
        ret = True

    logger.info("ret: {}".format(ret))

    return ret


@decorators.time_log
def exportComenziGest(baseURL, date, interval=1):
    """
    Se exporta comenzile de la gestiuni, ajung receptii in Gesto
    :param
        interval: 1 - default number of days
                  2 - 20 days
    :return:
    """

    # begining of month
    # startDate = date.replace(day=12)
    # startDate = date.replace(day=1, hour=0, minute=0, second=0)
    if interval == 1:
        start_days = 5
        end_days = 0
    elif interval == 2:
        start_days = 20
        end_days = 1
    else:
        1/0

    startDate = date - timedelta(days=start_days)
    startDate = startDate.replace(hour=0, minute=0, second=0, microsecond=0)
    # startDate = startDate.strftime("%d.%m.%Y")

    # startDate = datetime.datetime.strptime("2021-02-02", "%Y-%m-%d")

    # end of month
    # endDate = date.replace(day=25)
    # endDate = endDate + timedelta(days = 10)
    # endDate = endDate.replace(day=1)
    # endDate = endDate - timedelta(days=1)
    # endDate = endDate.replace(hour=23, minute=59, second=59)
    # endDate = endDate.strftime("%d.%m.%Y")
    endDate = date - timedelta(days=end_days)
    endDate = endDate.replace(hour=23, minute=59, second=59, microsecond=0)

    logger.info("startDate: {}".format(startDate))
    logger.info("endDate: {}".format(endDate))

    exported_receptions_notes = getExportedDeliveryNotes(baseURL, startDate, endDate)

    comenziGest = winmentor.getComenziGest(startDate, endDate)

    excludeCUI = util.getCfgVal("receptions", "excludeCUI")

    opStr = {
        "version": "1.1",
        "type": "reception",
        "company": util.getCfgVal("winmentor", "companyName"),
    }

    hour = util.getCfgVal("deliveryNote", "hour", "int")

    for (documentNo, val1) in comenziGest.items():
        # logger.info(documentNo)
        if not needs_exporting(val1, exported_receptions_notes):
            logger.info("Receptia exista: {}, {}, {}".format(documentNo, val1["date"], val1["destination"]))
            continue

        logger.info("Receptia nu exista sau a fost modificata: {}, {}, {}".format(documentNo, val1["date"], val1["destination"]))
        logger.info(val1)

        try:
            op = exported_receptions_notes[documentNo]
            # comanda was modified
            opStr["operation_id"] = op["id"]
        except KeyError:
            # remove operation_id from operation string
            opStr.pop('operation_id', None)

        opStr["relatedDocumentNo"] = documentNo

        # "date": "06.01.2020",
        # "destination": "18 Hateg",
        # "documentNo": "159",
        # "items": [
        #     {
        #         "qty": 40.0,
        opStr["source"] = {
                        "ro": excludeCUI,
                    }

        opStr["destination"] = {
                        "name": val1["destination"],
                        "type": "warehouse"
                    }

        date = [int(x) for x in val1["date"].split(".")]
        date = datetime.datetime(date[2], date[1], date[0])
        # logger.info(date)
        # logger.info(type(date))

        operationDate = datetime.datetime.now()
        opStr["operationDate"] = util.getTimestamp(operationDate)
        opStr["operationDateHuman"] = operationDate.strftime("%d/%m/%Y %H:%M:%S")

        if all([operationDate.day == date.day,
                operationDate.month == date.month,
                operationDate.year == date.year]):
            documentDate = operationDate
        else:
            documentDate = date.replace(hour=hour)

        branchStartDate = dt.strptime(util.getCfgVal("comenziGestStartDate", val1["destination"]), "%Y-%m-%d")
        logger.debug("branchStartDate: {}".format(branchStartDate))

        opStr["documentDate"] = util.getTimestamp(documentDate)
        opStr["documentDateHuman"] = documentDate.strftime("%d/%m/%Y %H:%M:%S")

        opStr["items"] = val1["items"]

        util.log_json(opStr)

        # 1/0

        opStrText = json.dumps(opStr, default=util.defaultJSON)

        if documentDate > branchStartDate:
            logger.info("{} > {}. Receptia se va importa in Gesto".format(documentDate, branchStartDate))

            r = util.SESSION.post(baseURL+"/importOperation/", data = opStrText)
            logger.info("Gesto response: %d, %s", r.status_code, r.text)
            if r.status_code != 200:
                logger.error("Gesto request failed: %d, %s", r.status_code, r.text)
                1/0
        else:
            logger.info("{} < {}. Receptia nu se va importa in Gesto".format(documentDate, branchStartDate))

        # 1/0


@decorators.time_log
def importAvize(baseURL, date):
    # begining of previous month
    startDate = date.replace(day=1)
    startDate = startDate - timedelta(days=1)
    startDate = startDate.replace(day=1, hour=0, minute=0, second=0)

    # startDate = startDate.strftime("%d.%m.%Y")
    # startDate = datetime.datetime.strptime("2020-05-01", "%Y-%m-%d")

    # end of month
    endDate = date.replace(day=25)
    endDate = endDate + timedelta(days = 10)
    endDate = endDate.replace(day=1)
    endDate = endDate - timedelta(days=1)
    endDate = endDate.replace(hour=23, minute=59, second=59)
    # endDate = endDate.strftime("%d.%m.%Y")
    # startDate = datetime.datetime.strptime("2020-02-29", "%Y-%m-%d")

    logger.info("startDate: {}".format(startDate))
    logger.info("endDate: {}".format(endDate))

    exported_delivery_notes = getExportedDeliveryNotes(baseURL, startDate, endDate)

    deliveryNotes = winmentor.getTransferuri(startDate, endDate)

    opStr = {
        "version": "1.0",
        "type": "reception",
        "company": util.getCfgVal("winmentor", "companyName"),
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

            if all([operationDate.day == date.day,
                    operationDate.month == date.month,
                    operationDate.year == date.year]):
                documentDate = operationDate
            else:
                documentDate = date.replace(hour=hour)

            for (destination, val3) in val2.items():
                opStr["destination"] = {
                            "name": winmentor.getGestiuneName(destination),
                            "type": "warehouse",
                            "winMentorcode": destination,
                        }

                for (documentNo, val4) in val3.items():
                    logger.info(documentNo)
                    winMentorDocumentNos.append(documentNo)
                    opStr["documentDate"] = util.getTimestamp(documentDate)
                    opStr["documentDateHuman"] = documentDate.strftime("%d/%m/%Y %H:%M:%S")

                    if documentNo in exported_delivery_notes:
                        exported_document = exported_delivery_notes[documentNo]
                        logger.info(exported_document)

                        exp_val = Decimal("{:.2f}".format(exported_document["value"]))
                        val4_val = Decimal("{:.2f}".format(val4["value"]))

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
                        logger.error("Gesto request failed: %d, %s", r.status_code, r.text)
                        1/0

                    # 1/0
                    opStr.pop('documentNo', None)
                    opStr.pop('items', None)
                    opStr.pop('operation_id', None)
                    opStr.pop('documentDate', None)
                opStr.pop('destination', None)
        opStr.pop('source', None)

    # winMentorDocumentNos.pop()
    # winMentorDocumentNos.pop()

    logger.info("{} winMentorDocumentNos: {}".format(len(winMentorDocumentNos), winMentorDocumentNos))
    exported_delivery_notes_document_nos = exported_delivery_notes.keys()
    logger.info("{} exported_delivery_notes_document_nos: {}".format(len(exported_delivery_notes_document_nos), exported_delivery_notes_document_nos))

    if len(winMentorDocumentNos) != 0 and len(exported_delivery_notes_document_nos) != len(winMentorDocumentNos):
        deleted_delivery_notes = []

        for dn in exported_delivery_notes_document_nos:
            if dn not in winMentorDocumentNos:
                dn_doc = exported_delivery_notes[dn]
                dn_doc["documentDateHuman"] = dt.fromtimestamp(dn_doc["documentDate"], datetime.UTC).strftime("%d/%m/%Y %H:%M:%S")
                dn_doc["destination"] = winmentor.getGestiuneName(dn_doc["simbolWinMentorDeliveryNote"])
                deleted_delivery_notes.append(dn_doc)

        logger.info("deleted_delivery_notes: {}".format(deleted_delivery_notes))

        template = loader.get_template("mail/admin/WinMentorDeletedDeliveryNotes.html")
        deleted_delivery_notes_cnt = len(deleted_delivery_notes)
        if deleted_delivery_notes_cnt != 0:
            subject = ngettext(
                "%(deleted_delivery_notes_cnt)d aviz sters din WinMentor",
                "%(deleted_delivery_notes_cnt)d avize sterse din WinMentor",
                deleted_delivery_notes_cnt
                ) % {
                    'deleted_delivery_notes_cnt': deleted_delivery_notes_cnt,
                }

            html_part = template.render({
                'HOME_URL': settings.HOME_URL,
                "subject": subject,
                "deleted_delivery_notes": deleted_delivery_notes,
            })
            # send_email(subject, html_part, location=False)
            send_email(subject, html_part, toEmails=util.getCfgVal("client", "notificationEmails"), location=False)

@decorators.time_log
def importaFacturiIntrare(baseURL, date):
    # begining of previous month
    startDate = date.replace(day=1)
    startDate = startDate - timedelta(days=1)
    startDate = startDate.replace(day=1, hour=0, minute=0, second=0)

    # startDate = startDate.strftime("%d.%m.%Y")
    # startDate = datetime.datetime.strptime("2020-05-01", "%Y-%m-%d")

    # end of month
    endDate = date.replace(day=25)
    endDate = endDate + timedelta(days = 10)
    endDate = endDate.replace(day=1)
    endDate = endDate - timedelta(days=1)
    endDate = endDate.replace(hour=23, minute=59, second=59)
    # endDate = endDate.strftime("%d.%m.%Y")
    # startDate = datetime.datetime.strptime("2020-02-29", "%Y-%m-%d")

    logger.info("startDate: {}".format(startDate))
    logger.info("endDate: {}".format(endDate))

    exported_receptions = getExportedReceptions(baseURL, startDate, endDate)

    winmentor.setLunaLucru(startDate.month, startDate.year)
    winmentor.getIntrari(startDate.month)

    winmentor.setLunaLucru(endDate.month, endDate.year)
    winmentor.getIntrari(endDate.month)

    receptions = winmentor.intrari

    opStr = {
        "version": "1.4",
        "type": "reception",
        "company": util.getCfgVal("winmentor", "companyName"),
    }

    hour = util.getCfgVal("receptions", "hour", "int")
    destinations = util.getCfgVal("receptions", "destinations")

    winMentorDocumentNos = []

    for month, details in receptions.items():
        for cui, receptions in details.items():
            opStr["source"] = {
                "type": "company",
                "ro": cui.replace(' ', ''),
            }

            for rec_no, data in receptions.items():
                if len(data['items']) == 0:
                    logger.info('{} - {} - {} - has no items'.format(cui, rec_no, data['data']))
                    continue

                destination = data['items'][0]['simbGest']

                if destination in ['', None]:
                    for item in data['items'][1:]:
                        if item['simbGest'] not in ['', None]:
                            destination =  item['simbGest']
                            break

                if destination not in destinations:
                    logger.info('{} - {} - {} - destination {} is not allowed, check config_local.receptions.destinations .'.format(cui, rec_no, data['data'], data['items'][0]['simbGest']))
                    continue

                date = [int(x) for x in data['data'].split(".")]
                date = datetime.datetime(date[2], date[1], date[0])
                # logger.info(date)
                # logger.info(type(date))

                operationDate = datetime.datetime.now()
                opStr["operationDate"] = util.getTimestamp(operationDate)
                opStr["operationDateHuman"] = operationDate.strftime("%d/%m/%Y %H:%M:%S")

                if all([operationDate.day == date.day,
                        operationDate.month == date.month,
                        operationDate.year == date.year]):
                    documentDate = operationDate
                else:
                    documentDate = date.replace(hour=hour)

                opStr["destination"] = {
                    "type": "warehouse",
                    "winMentorcode": destination,
                }

                logger.info(rec_no)
                winMentorDocumentNos.append(rec_no)
                opStr["documentDate"] = util.getTimestamp(documentDate)
                opStr["documentDateHuman"] = documentDate.strftime("%d/%m/%Y %H:%M:%S")

                if rec_no in exported_receptions:
                    exported_document = exported_receptions[rec_no]
                    logger.info(exported_document)

                    exp_val = Decimal("{:.2f}".format(exported_document["value"]))
                    rec_doc_val = Decimal("{:.2f}".format(data["value"]))

                    logger.info("count: {} - {}, value: {} - {}, date: {} - {}, destination: {} - {}".format(
                        exported_document["itemsCount"],
                        len(data["items"]),
                        exp_val,
                        rec_doc_val,
                        datetime.datetime.fromtimestamp(exported_document["documentDate"], datetime.UTC).date(),
                        documentDate.date(),
                        destination,
                        exported_document["simbolWinMentorDeliveryNote"]
                    ))

                    if (destination == exported_document["simbolWinMentorDeliveryNote"]
                        and datetime.datetime.fromtimestamp(exported_document["documentDate"], datetime.UTC).date() == documentDate.date()
                        and exported_document["itemsCount"] == len(data["items"])
                        and exp_val == rec_doc_val
                    ):
                        logger.info("Receptia {} exista".format(rec_no))
                        continue
                    else:
                        logger.info("Receptia {} a fost modificata".format(rec_no))
                        logger.info("gesto-wm ... count: {} - {}, value: {} - {}, date: {} - {}, destination: {} - {}".format(
                            exported_document["itemsCount"],
                            len(data["items"]),
                            exp_val,
                            rec_doc_val,
                            datetime.datetime.fromtimestamp(exported_document["documentDate"], datetime.UTC).date(),
                            documentDate.date(),
                            destination,
                            exported_document["simbolWinMentorDeliveryNote"]
                        ))

                        opStr["operation_id"] = exported_document["id"]
                        opStr["documentNo"] = exported_document["documentNo"]
                        # if int(documentNo) not in [45260, 45261]:
                        #     1/0

                else:
                    logger.info("Receptia {} nu exista".format(rec_no))


                opStr["relatedDocumentNo"] = rec_no
                opStr["items"] = []

                for item in data["items"]:
                    opStr["items"].append({
                        "winMentorCode": item['idArticol'],
                        "opPrice": item['pret'].replace(',', '.'),
                        "qty": item['cant'].replace(',', '.'),
                        "name": winmentor.getProduct(item['idArticol'])["Denumire"]
                    })

                util.log_json(opStr)

                opStrText = json.dumps(opStr, default=util.defaultJSON)

                r = util.SESSION.post(baseURL+"/importOperation/", data = opStrText)

                logger.info("Gesto response: %d, %s", r.status_code, r.text)

                if r.status_code != 200:
                    logger.error("Gesto request failed: %d, %s", r.status_code, r.text)
                    1/0

            opStr.pop('documentNo', None)
            opStr.pop('items', None)
            opStr.pop('operation_id', None)
            opStr.pop('documentDate', None)
            opStr.pop('destination', None)

        opStr.pop('source', None)

    logger.info("{} winMentorDocumentNos: {}".format(len(winMentorDocumentNos), winMentorDocumentNos))
    exported_receptions_document_nos = exported_receptions.keys()
    logger.info("{} exported_receptions_document_nos: {}".format(len(exported_receptions_document_nos), exported_receptions_document_nos))

    if len(winMentorDocumentNos) != 0 and len(exported_receptions_document_nos) != len(winMentorDocumentNos):
        deleted_receptions = []

        for dn in exported_receptions_document_nos:
            if dn not in winMentorDocumentNos:
                dn_doc = exported_receptions[dn]
                dn_doc["documentDateHuman"] = dt.fromtimestamp(dn_doc["documentDate"], datetime.UTC).strftime("%d/%m/%Y %H:%M:%S")
                dn_doc["destination"] = winmentor.getGestiuneName(dn_doc["simbolWinMentorDeliveryNote"])
                deleted_receptions.append(dn_doc)

        logger.info("deleted_receptions: {}".format(deleted_receptions))

        template = loader.get_template("mail/admin/WinMentorDeletedReceptions.html")
        deleted_receptions_cnt = len(deleted_receptions)
        if deleted_receptions_cnt != 0:
            subject = ngettext(
                "%(deleted_receptions_cnt)d receptie stearsa din WinMentor",
                "%(deleted_receptions_cnt)d receptii sterse din WinMentor",
                deleted_receptions_cnt
                ) % {
                    'deleted_receptions_cnt': deleted_receptions_cnt,
                }

            html_part = template.render({
                'HOME_URL': settings.HOME_URL,
                "subject": subject,
                "deleted_receptions": deleted_receptions,
            })
            # send_email(subject, html_part, location=False)
            send_email(subject, html_part, toEmails=util.getCfgVal("client", "notificationEmails"), location=False)


# return: NTR_G
# reception: NTA_G
# sale: FI_G
@decorators.time_log
def getGestoDocuments(baseURL, branch, operationType, excludeCUI=None, endDate = None, work_date = None, daysDelta = 7):
    """
    @param branch: Gesto branch used for request
    @tparam [datetime] startDate: first day of request, defaults to today
    @tparam [numeric] daysDelta: request for how many days, defaults to 7
    @return processed json if successfull, None otherwise

    """

    if work_date is None:
        work_date = dt.today()

    # opDate = datetime.datetime.strptime("2018-06-01", "%Y-%m-%d")
    # winmentor.transferExists(10, opDate)
    # 1/0
    # endDate = min(endDate, datetime.datetime.strptime("2018-04-30 23:59:59", "%Y-%m-%d %H:%M:%S"))
    # endDate = None

    logger.info("Getting {} from Gesto for {}, {}".format(operationType, branch, tokens[branch]))
    if endDate is None:
        endDate = dt.today()
        endDate = endDate.replace(hour=23, minute=59, second=59)

    if operationType == "reception":
        # start of previousMonth
        startDate = dt.today().replace(day=1, hour=0, minute=0, second=0)
        startDate = startDate - timedelta(days=1)
        startDate = startDate.replace(day=1, hour=0, minute=0, second=0)
        endDate = endDate - timedelta(days=1)
        # startDate = datetime.datetime.strptime("2022-01-26", "%Y-%m-%d")
        # endDate = datetime.datetime.strptime("2022-02-01", "%Y-%m-%d")
    elif operationType == "supplyOrder":
        startDate = work_date.replace(hour=0, minute=0, second=0)
        # startDate = startDate - timedelta(days = 1)
        # endDate = startDate + timedelta(days = daysDelta)
        endDate = startDate + timedelta(days = 1)
        # startDate = datetime.datetime.strptime("2021-10-25", "%Y-%m-%d")
        # endDate = datetime.datetime.strptime("2021-10-26", "%Y-%m-%d")
    elif operationType in ("return", "notaConstatareDiferente"):
        # start of previousMonth
        startDate = dt.today().replace(day=1, hour=0, minute=0, second=0)
        startDate = startDate - timedelta(days=1)
        startDate = startDate.replace(day=1, hour=0, minute=0, second=0)
        endDate = endDate - timedelta(days=1)
        # startDate = datetime.datetime.strptime("2022-01-10", "%Y-%m-%d")
        # endDate = datetime.datetime.strptime("2022-01-17", "%Y-%m-%d")
    elif operationType == "sale":
        if daysDelta!=1:
            # startDate = dt.today().replace(day=1, hour=0, minute=0, second=0)
            # startDate = startDate - timedelta(days=1)
            # startDate = endDate.replace(day=1, hour=0, minute=0, second=0)
            endDate = endDate.replace(day=1) - datetime.timedelta(days=1)
            endDate = endDate.replace(hour=23, minute=59, second=59)
            startDate = endDate.replace(day=1, hour=0, minute=0, second=0)
        else:
            # preia vanzarile facturate pe o anumita zi
            endDate = endDate.replace(hour=23, minute=59, second=59)
            startDate = endDate.replace(hour=0, minute=0, second=0)
    else :
        startDate = (endDate - timedelta(days = daysDelta)).replace(hour=0, minute=0, second=0)

    branchStartDate = dt.strptime(util.getCfgVal("receptionsStartDate", branch), "%Y-%m-%d")

    logger.debug("startDate: {}".format(startDate))
    logger.debug("branchStartDate: {}".format(branchStartDate))
    startDate = max([startDate, branchStartDate])

    logger.debug("startDate: {}".format(startDate))
    logger.debug("endDate: {}".format(endDate))

    onlyKeepStockProducts = False
    id = None
    # id = 46405157
    # if operationType == "reception":
    #     id = 49095512
    #     onlyKeepStockProducts = True
    # if operationType == "return":
    #     id = 46966370

    if id is not None:
        url = baseURL + "/operations/{}/?".format(id)
    else:
        url = baseURL + "/operations/?"
        url += "&type=" + operationType

        if startDate is not None:
            startDate = util.getTimestamp(startDate)
            url += "&dateBegin="+str(startDate)
        if endDate is not None:
            endDate = util.getTimestamp(endDate)
            url += "&dateEnd="+str(endDate)

        logger.debug("startDate: {}".format(dt.fromtimestamp(startDate, datetime.UTC)))
        logger.debug("endDate: {}".format(dt.fromtimestamp(endDate, datetime.UTC)))

    if excludeCUI is not None:
        url += "&excludeCUI="+str(excludeCUI)

    if onlyKeepStockProducts:
        url += "&onlyKeepStockProducts=1"

    url += "&winMentor=1"

    if operationType == "sale":
        url += "&showInvoicedSales=1"

    urlCount = url + "&pageSize=1"
    urlCount += "&page=1"
    logger.debug(url)

    token = tokens[branch]
    logger.debug("Gesto request token: {}".format(token))

    ret = []

    r = util.SESSION.get(urlCount, headers={'GESTOTOKEN': token})

    if r.status_code != 200:
        logger.error("Gesto request failed: %d, %s", r.status_code, r.text)
    else:
        retJSON = r.json()
        util.log_json(retJSON)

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

        pageSize = 100
        pagesCount = int((totalRecords + pageSize - 1) / pageSize)
        print("pagesCount: {}".format(pagesCount))

        for ctr in range(1, pagesCount + 1):
            urlPage = url + "&pageSize="+str(pageSize)
            urlPage += "&page="+str(ctr)
            logger.debug("{}, {}, {}".format(ctr, pagesCount, urlPage))

            r = util.SESSION.get(urlPage, headers={'GESTOTOKEN': token})
            retJSON = r.json()

            tot = len(retJSON["data"])
            for ctr2, op in enumerate(retJSON["data"], start=1):
                logger.debug("{}, {}, {}".format(ctr2, tot, op["id"]))
                if op["id"] in [83344696, ]:
                    continue

                # gestoData = retJSON["data"]
                # if util.isArray(gestoData) and len(gestoData) >= 1:
                if op["type"] == "reception":
                    # Get partener from gesto
                    gestoPartener = util.fixupCUI(op["source"]["code"])
                    if gestoPartener == '':
                        gestoPartener = util.fixupCUI(op["source"]["ro"])

                    logger.info("gestoPartener = {}".format(gestoPartener))

                    # op["items"] = op["items"]
                    if int(gestoPartener) > 1500 \
                    or int(gestoPartener) < 0:
                        winmentor.addReception(op)
                    else:
                        # if op["id"] != 108814842:
                        #     continue
                        deliveryNoteReceptionsDate = datetime.datetime.strptime("2018-06-01", "%Y-%m-%d")
                        opDate = dt.fromtimestamp(op["documentDate"], datetime.UTC)
                        logger.info("deliveryNoteReceptionsDate = {}".format(deliveryNoteReceptionsDate))
                        logger.info("opDate = {}".format(opDate))

                        if opDate > deliveryNoteReceptionsDate:
                            winmentor.addWorkOrderFromOperation(op)
                            # 1/0

                    # 1/0

                elif op["type"] == "supplyOrder":
                    winmentor.addSupplyOrder(op)
                elif op["type"] == "sale":
                    ret.append(winmentor.addSale(op))
                elif op["type"] in ["return", "notaConstatareDiferente"]:
                    winmentor.addWorkOrderFromOperation(op)

                # if ctr2==1:
                #     1/0

    return ret


@decorators.time_log
def getExportWinMentorData():
    """
    @return: True cand Gesto a raspuns de la prima cerere ca nu e niciun raport de exportat, False
        cand a gasit rapoarte, None cand prima cerere a esuat si nu stim
    """
    baseURL = util.getCfgVal("gesto", "url")
    token = util.getCfgVal("winmentor", "companyToken")
    url = baseURL + "/report/exportWinMentorData/"
    found_reports = False

    while True:
        # until no other exported report exists
        url = baseURL + "/report/exportWinMentorData/"

        r = util.SESSION.get(url, headers={'GESTOTOKEN': token})

        if r.status_code != 200:
            logger.error("Gesto request failed: %d, %s", r.status_code, r.text)

            return False if found_reports else None
        else:
            retJSON = r.json()
            util.log_json(retJSON)

            if retJSON["report_id"] is not None:
                found_reports = True

                if isinstance(retJSON["report_data"], list):
                    # doar monetarele pot veni ca lista, cate unul pe POS;
                    # le adaug pe toate si raportul e reusit doar daca toate au reusit
                    results = [winmentor.addMonetare(rd) for rd in retJSON["report_data"]]
                    ret = all(results)
                elif retJSON["report_data"]["data"] == "monetare":
                    ret = winmentor.addMonetare(retJSON["report_data"])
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
                elif retJSON["report_data"]["data"] == "plati_incasari":
                    # cand schimba cei de la mentor sa permita prin docimpserver
                    pass
                else:
                    1/0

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

                return not found_reports

    return False


def operationsMarkedForWinMentorExportURL(baseURL):
    url = baseURL + "/operations/?"
    url += "&markedForWinMentorExport=1"
    url += "&onlyKeepStockProducts=1"

    return url


# optiunile care doar restrang sau parametrizeaza o rulare, fara sa-i adauge o actiune
NON_ACTION_OPTIONS = ("--branches", "--verify", "--workDate", "--days-ago", "--minutes-ago", "--hours-back")


# o pre-verificare agatata ar tine rularea pana la pragul din orar; peste cateva secunde
# renuntam la ea si rulam complet
PRECHECK_TIMEOUT = 30


GESTO_EXPORT_OPTIONS = ("--markedForWinMentorExport", "--exportWinMentorData")


def only_gesto_export_requested(opts):
    """True cand rularea nu face decat exportul operatiilor marcate si/sau al rapoartelor din Gesto;
    numai o astfel de rulare poate fi declarata goala dupa ce ambele au raspuns ca nu e nimic."""
    actions = {opt for opt, arg in opts if opt not in NON_ACTION_OPTIONS and bool(int(arg))}

    return bool(actions) and actions <= set(GESTO_EXPORT_OPTIONS)


def run_result(gesto_results):
    """Linia de rezultat de la finalul rularii, sau None cand rularea n-a exportat nimic din Gesto.

    gesto_results are cate un element per cerere de export facuta spre Gesto: True = Gesto n-are
    nimic, False = a gasit operatii sau rapoarte, None = cererea a esuat. Rularea e goala cand
    nicio cerere n-a gasit nimic de exportat."""
    if not gesto_results:
        return None

    if any(result is False for result in gesto_results):
        return settings.RUN_RESULT_NOT_EMPTY

    return settings.RUN_RESULT_EMPTY


def gesto_has_work(url, token, what, count_of):
    """False doar cand Gesto raspunde sigur ca nu are nimic de exportat.

    La orice indoiala (cerere esuata, raspuns neasteptat, Gesto fara raspunsul cerut) intoarce
    True: o pre-verificare care nu s-a putut face nu are voie sa opreasca exportul.

    @param what: ce se pre-verifica, pentru jurnal
    @param count_of: scoate numarul de elemente de exportat din raspunsul JSON"""
    log = logging.getLogger(__name__)

    try:
        r = util.SESSION.get(url, headers={'GESTOTOKEN': token}, timeout=PRECHECK_TIMEOUT)

        if r.status_code != 200:
            log.warning("Pre-verificarea %s: Gesto a raspuns %d, rulez complet", what, r.status_code)
            return True

        return count_of(r.json()) != 0
    except Exception:
        log.exception("Pre-verificarea %s a esuat, rulez complet", what)
        return True


def has_operations_marked_for_export(baseURL, token):
    return gesto_has_work(operationsMarkedForWinMentorExportURL(baseURL), token, "operatiilor marcate",
                          lambda response: response["range"]["totalRecords"])


def has_reports_to_export(baseURL, token):
    """Numara rapoartele de exportat dupa tabela de export din Gesto, fara sa le construiasca;
    un Gesto care nu are inca adresa de numarare raspunde 404 si rularea ramane completa."""
    return gesto_has_work(baseURL + "/report/exportWinMentorData/count/", token, "rapoartelor de exportat",
                          lambda response: response["count"])


def enabled_options(opts):
    return {opt for opt, arg in opts if bool(int(arg))}


def log_nothing_to_export(opts):
    """Scrie, pentru fiecare fel de export pe care il cere rularea, ca Gesto n-are nimic de exportat."""
    requested = enabled_options(opts)

    if "--markedForWinMentorExport" in requested:
        logger.info(settings.NOTHING_TO_EXPORT)

    if "--exportWinMentorData" in requested:
        logger.info(settings.NO_REPORTS_TO_EXPORT)


def nothing_to_export_in_gesto(opts, baseURL, branch_token, company_token):
    """True cand rularea nu face decat exportul din Gesto si Gesto a raspuns sigur ca nu are nimic
    de exportat la niciuna dintre cererile ei; se intreaba doar ce rularea chiar ar cere."""
    if not only_gesto_export_requested(opts):
        return False

    requested = enabled_options(opts)

    if "--markedForWinMentorExport" in requested and has_operations_marked_for_export(baseURL, branch_token):
        return False

    if "--exportWinMentorData" in requested and has_reports_to_export(baseURL, company_token):
        return False

    return True


@decorators.time_log
def getGestoDocumentsMarkedForWinMentorExport(baseURL, branch):
    """
    @param branch: Gesto branch used for request
    @return: True cand Gesto a raspuns ca nu e nicio operatie marcata, False cand a gasit operatii,
        None cand cererea a esuat si nu stim
    """

    logger.info("Getting all operations marked for WinMentorExport")
    url = operationsMarkedForWinMentorExportURL(baseURL)
    logger.debug(url)

    token = tokens[branch]
    logger.debug("Gesto request token: {}".format(token))

    r = util.SESSION.get(url, headers={'GESTOTOKEN': token})

    if r.status_code != 200:
        logger.error("Gesto request failed: %d, %s", r.status_code, r.text)

        return None
    else:
        retJSON = r.json()
        util.log_json(retJSON)

        totalRecords = retJSON["range"]["totalRecords"]
        logger.info("{} operations".format(totalRecords))
        if totalRecords == 0:
            return True

        # if retJSON["data"][0]["simbolWinMentorReception"] in [None, "nil"]:
        #     if retJSON["data"][0]["type"] == "supplyOrder":
        #         locatia = retJSON["data"][0]["source"]["name"]
        #     else:
        #         locatia = retJSON["data"][0]["destination"]["name"]

        #     txtMail = "Locatia {} nu are setat un simbol pentru WinMentor".format(locatia)

        #     ngp_body = {
        #         "subject": txtMail,
        #         "body": txtMail,
        #         "hours": 2
        #     }

        #     baseURL = util.getCfgVal("gesto", "url")
        #     r = requests.post(baseURL+"/api/gestoProblems/", json=ngp_body)
        #     logger.info("{} - {}".format(r.status_code, r.text))

        #     return

        totalRecords = retJSON["range"]["totalRecords"]
        logger.info("{} operations".format(totalRecords))

        for ctr, op in enumerate(retJSON["data"], start=1):
            logger.debug("{}, {}, {}".format(ctr, totalRecords, op["id"]))

            is_exported_OK = True

            if op["type"]== "reception":
                # Get partener from gesto
                gestoPartener = util.fixupCUI(op["source"]["code"])
                if gestoPartener == '':
                    gestoPartener = util.fixupCUI(op["source"]["ro"])

                logger.info("gestoPartener = {}".format(gestoPartener))

                # op["items"] = op["items"]
                if int(gestoPartener) > 1500 \
                or int(gestoPartener) < 0:
                    winmentor.addReception(op)
                else:
                    is_exported_OK = winmentor.addWorkOrderFromOperation(op)

            elif op["type"] == "supplyOrder":
                if not op["products_missing_category"]:
                    winmentor.addSupplyOrder(op)
                pass
            elif op["type"] == "sale":
                add_doc_ret = winmentor.addSale(op)
                if add_doc_ret == False:
                    is_exported_OK = False
            elif op["type"] in ["return", "notaConstatareDiferente"]:
                is_exported_OK = winmentor.addWorkOrderFromOperation(op)
            elif op["type"] == "deliveryNote":
                # doar Andalusia trimite avizele in WinMentor; la celelalte firme raman confirmate ca pana acum
                if winmentor.companyName == "Andalusia":
                    is_exported_OK = winmentor.addWorkOrderFromOperation(op)
            elif op["type"] in ["scrap"]:
                add_doc_ret = winmentor.addNotaDiminuareStoc(op)
                if add_doc_ret == False:
                    is_exported_OK = False
            else:
                # un tip fara ramura nu e trimis, deci nu il confirmam in Gesto
                logger.warning("Operatia {} de tip {} nu are export in WinMentor, o las marcata".format(op["id"], op["type"]))
                is_exported_OK = False

            if is_exported_OK:
                url = baseURL + "/operations/{}/exportedWinMentor/".format(op["id"])
                r = util.SESSION.put(url, headers={'GESTOTOKEN': token})
                logger.info(r)

            # if ctr==1:
            #     1/0

    return False


def main():
    global logger, winmentor, tokens

    logger = None
    winmentor = None

    try:
        # Set DJANGO for email support

        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "settings")
        django.setup()

        start = dt.now()

        # with open('d:\\gestoClientWME\\debug\\silviu.log', 'wb') as f:
        #     f.write(start.strftime("%Y-%m-%d %H:%M:%S"))

        # 1/0

        # # TODO here for testing
        # intrari, rc = winmentor._stat.GetIntrari()
        # result = []
        # keys = (
        #        "partenerId",
        #        "data",
        #        "nrDoc",
        #        "idArticol",
        #        "cant", # cantitate
        #        "um",
        #        "pret",
        #        "simbGest",
        #        "_"
        #        )
        # if (rc == 0) and util.isArray(intrari):
        #     for intrare in intrari:
        #         val = winmentor._colonListToDict(keys, intrare)
        #         print(repr(val))

        # sys.exit(0)
        # # TODO -- END TESTING --

        branches = util.getCfgVal("gesto", "branches")
        branches_monetare = util.getCfgVal("gesto", "branches_monetare")

        workdate = None
        doExportReceptions = False
        doExportSales = False
        doExportReturns = False
        doExportNotaConstatareDiferente = False
        doExportSupplyOrders = False
        doGenerateWorkOrders = False
        doGenerateIntrariDinProductie = False
        doGenerateMonetare = False
        doImportAvize = False
        doImportFacturiIntrare = False
        doExportComenziGest = False
        doExportSummaryTransfers = False
        doExportSummaryBonDeConsum = False

        doVerify = False
        companyName = util.getCfgVal("winmentor", "companyName")
        if companyName == "Panemar morarit si panificatie SRL":
            doVerify = True

        markedForWinMentorExport = False
        exportWinMentorData = False

        days_ago = 100
        minutes_ago = 15
        hours_back = None
        do_verify_last_run_finished = False
        do_delete_old_trace_files = False
        do_delete_empty_trace_files = False

        usage = '{} --exportReceptions=<> --generateWorkOrders=<> --generateIntrariDinProductie=<> --generateMonetare=<> --importAvize=<> --importFacturiIntrare=<> --exportComenziGest=<> --exportSummaryTransfers=<> --exportSummaryBonDeConsum=<> --exportSales=<> --exportReturns=<> --exportNotaConstatareDiferente=<> --exportSupplyOrders=<> --branches=<> --verify=<> --markedForWinMentorExport=<> --exportWinMentorData=<> --workDate=<YYYY-MM-DD> --verify-last-run-finished=<> --delete-old-trace-files=<> --days-ago=<> --delete-empty-trace-files=<> --minutes-ago=<> --hours-back=<>'.format(sys.argv[0])

        try:
            # logger.info(sys.argv)
            opts, args = getopt.getopt(sys.argv[1:],"h",["exportReceptions=",
                                     "exportSales=",
                                     "exportReturns=",
                                     "exportNotaConstatareDiferente=",
                                     "exportSupplyOrders=",
                                     "generateWorkOrders=",
                                     "generateIntrariDinProductie=",
                                     "generateMonetare=",
                                     "importAvize=",
                                     "importFacturiIntrare=",
                                     "exportComenziGest=",
                                     "exportSummaryTransfers=",
                                     "exportSummaryBonDeConsum=",
                                     "branches=",
                                     "verify=",
                                     "workDate=",
                                     "markedForWinMentorExport=",
                                     "exportWinMentorData=",
                                     "verify-last-run-finished=",
                                     "delete-old-trace-files=",
                                     "days-ago=",
                                     "delete-empty-trace-files=",
                                     "minutes-ago=",
                                     "hours-back=",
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
            elif opt in ("--exportSales"):
                doExportSales = bool(int(arg))
            elif opt in ("--exportReturns"):
                doExportReturns = bool(int(arg))
            elif opt in ("--exportNotaConstatareDiferente"):
                doExportNotaConstatareDiferente = bool(int(arg))
            elif opt in ("--exportSupplyOrders"):
                doExportSupplyOrders = bool(int(arg))
            elif opt in ("--generateWorkOrders"):
                doGenerateWorkOrders = bool(int(arg))
            elif opt in ("--generateIntrariDinProductie"):
                doGenerateIntrariDinProductie = bool(int(arg))
            elif opt in ("--generateMonetare"):
                doGenerateMonetare = bool(int(arg))
            elif opt in ("--importAvize"):
                doImportAvize = bool(int(arg))
            elif opt in ("--importFacturiIntrare"):
                doImportFacturiIntrare = bool(int(arg))
            elif opt in ("--exportComenziGest"):
                doExportComenziGest = int(arg)
            elif opt in ("--exportSummaryTransfers"):
                doExportSummaryTransfers = bool(int(arg))
            elif opt in ("--exportSummaryBonDeConsum"):
                doExportSummaryBonDeConsum = bool(int(arg))
            elif opt in ("--branches"):
                branches = [x.strip().replace("_", " ") for x in arg.split(",")]
            elif opt in ("--workDate"):
                workdate = dt.strptime(arg, "%Y-%m-%d")
            elif opt in ("--verify"):
                doVerify = bool(int(arg))
            elif opt in ("--markedForWinMentorExport"):
                markedForWinMentorExport = bool(int(arg))
            elif opt in ("--exportWinMentorData"):
                exportWinMentorData = bool(int(arg))
            elif opt in ("--verify-last-run-finished"):
                do_verify_last_run_finished = bool(int(arg))
            elif opt in ("--delete-old-trace-files"):
                do_delete_old_trace_files = bool(int(arg))
            elif opt in ("--days-ago"):
                days_ago = int(arg)
            elif opt in ("--delete-empty-trace-files"):
                do_delete_empty_trace_files = bool(int(arg))
            elif opt in ("--minutes-ago"):
                minutes_ago = int(arg)
            elif opt in ("--hours-back"):
                hours_back = int(arg)

        # Maintenance runs get their own log name so verify_last_run_finished skips them
        is_maintenance = do_verify_last_run_finished or do_delete_old_trace_files or do_delete_empty_trace_files

        # Get logger
        util.setup_logging(log_details = settings.MAINTENANCE_LOG_DETAILS if is_maintenance else None)
        logger = logging.getLogger(name = __name__)

        logger.info(">>> {}()".format(inspect.stack()[0][3]))
        logger.info("START")
        logger.info(opts)
        logger.info(args)

        # maintenance nu are nevoie de WinMentor; verify_last_run_finished trebuie sa poata
        # raporta tocmai cazul in care conexiunea COM e blocata
        # un job zilnic poate cere ambele: dupa cea pe vechime trece si curatarea rularilor goale,
        # ca plasa pentru ce a scapat jobului orar
        if do_delete_old_trace_files or do_delete_empty_trace_files:
            if do_delete_old_trace_files:
                maintenance.delete_old_trace_files(days_ago)

            if do_delete_empty_trace_files:
                maintenance.delete_empty_trace_files(minutes_ago, hours_back)

            return settings.EXIT_OK

        if do_verify_last_run_finished:
            maintenance.verify_last_run_finished()
            return settings.EXIT_OK

        # tokens = util.getCfgOptsDict("tokens")
        tokens = util.getTokens()

        # serverele ramase dintr-un run incheiat ar tine verificarea de mai jos aprinsa
        # la infinit, deci mai intai scapam de ele
        WinMentor.killOrphanDocImpServers()

        # o singura verificare per run, inainte de Dispatch(): DocImpServer.exe activ inseamna
        # un import dintr-un run anterior inca in curs sau blocat
        started_at = WinMentor.docImpServerStartedAt()

        if started_at is not None:
            # cat timp sta in bugetul rularii, DocImpServer face un import in curs, nu unul
            # intepenit: ne retragem si il lasam sa termine, fara sa alarmam pe nimeni
            now = datetime.datetime.now()
            timeout = util.run_timeout()
            running_for = (now - started_at).total_seconds()

            if running_for <= timeout:
                logger.info(settings.DOC_IMP_SERVER_BUSY + "{:.0f} s, sub pragul de {} s".format(running_for, timeout))
                logger.info(settings.RUN_RESULT_EMPTY)

                return settings.EXIT_OK

            logger.info(settings.DOC_IMP_SERVER_RUNNING)

            # numele firmei intra in subiect: toate serverele scriu pe acelasi canal ntfy,
            # iar Gesto grupeaza problemele dupa el, deci trebuie sa ramana constant
            company = util.getCfgVal("winmentor", "companyName")
            subject = f"{settings.DOC_IMP_SERVER_RUNNING} - {company}"
            body = util.doc_imp_server_status(started_at, now)

            # durata din corp se schimba la fiecare rulare: dedublat si pe corp, fiecare
            # raportare ar parea noua si ar notifica
            if util.report_problem(subject, body, hours=0.3, verify_text=False):
                util.send_push_notification(subject, body, True)

            return settings.EXIT_DOC_IMP_SERVER_RUNNING

        baseURL = util.getCfgVal("gesto", "url")

        # pornirea DocImpServer e partea scumpa a unei rulari; fara nimic de exportat in Gesto n-are
        # ce exporta, deci nu o mai pornim. Doar pentru rularile care nu fac altceva.
        if nothing_to_export_in_gesto(opts, baseURL, tokens[branches[0]],
                                      util.getCfgVal("winmentor", "companyToken")):
            log_nothing_to_export(opts)
            logger.info(settings.RUN_RESULT_EMPTY)

            return settings.EXIT_OK

        # Connect to winmentor
        winmentor = WinMentor(firma = util.getCfgVal("winmentor", "firma"),
                              companyName = util.getCfgVal("winmentor", "companyName"),
                              an=start.year,
                              luna=start.month)
        if not winmentor:
            logger.error("Failed to get winmentor object")
            1/0

        # winmentor.importaIncasareTest()
        # winmentor.importaPlataTest()

        # 1/0

        logger.info( 'markedForWinMentorExport {}'.format(markedForWinMentorExport))
        logger.info( 'exportWinMentorData {}'.format(exportWinMentorData))
        logger.info( 'exportReceptions {}'.format(doExportReceptions))
        logger.info( 'exportSales {}'.format(doExportSales))
        logger.info( 'exportReturns {}'.format(doExportReturns))
        logger.info( 'exportNotaConstatareDiferente {}'.format(doExportNotaConstatareDiferente))
        logger.info( 'exportSupplyOrders {}'.format(doExportSupplyOrders))
        logger.info( 'generateWorkOrders {}'.format(doGenerateWorkOrders))
        logger.info( 'generateIntrariDinProductie {}'.format(doGenerateIntrariDinProductie))
        logger.info( 'generateMonetare {}'.format(doGenerateMonetare))
        logger.info( 'importAvize {}'.format(doImportAvize))
        logger.info( 'importFacturiIntrare {}'.format(doImportFacturiIntrare))
        logger.info( 'exportComenziGest {}'.format(doExportComenziGest))
        logger.info( 'exportSummaryTransfers {}'.format(doExportSummaryTransfers))
        logger.info( 'exportSummaryBonDeConsum {}'.format(doExportSummaryBonDeConsum))
        logger.info( 'branches: {}'.format(branches))
        logger.info( 'verify: {}'.format(doVerify))

        daysDelta = util.getCfgVal("gesto", "daysDelta", "int")

        logger.info("Using workdate: {}".format(workdate))

        # end of day
        if workdate is None:
            endDate = dt.today()
        else:
            endDate = workdate

        endDate = endDate.replace(hour=23, minute=59, second=59)
        logger.info("Using end date: {}".format(endDate))

        gesto_results = []

        if markedForWinMentorExport:
            gesto_results.append(getGestoDocumentsMarkedForWinMentorExport(
                            baseURL = baseURL,
                            branch = branches[0]
                        ))

        if exportWinMentorData:
            gesto_results.append(getExportWinMentorData())

        if doExportReceptions:
            # if dt.now().hour == 13:
            #     logger.info(">>> E ora 12, nu prelua receptiile")
            #     exit()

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

        if doExportSales:
            for branch in branches:
                getGestoDocuments(
                        baseURL = baseURL,
                        branch = branch,
                        operationType="sale",
                        endDate = endDate,
                        daysDelta = daysDelta,
                        )

        if doExportReturns:
            for branch in branches:
                getGestoDocuments(
                        baseURL = baseURL,
                        branch = branch,
                        operationType="return",
                        endDate = endDate,
                        daysDelta = daysDelta,
                        )

        if doExportNotaConstatareDiferente:
            for branch in branches:
                getGestoDocuments(
                        baseURL = baseURL,
                        branch = branch,
                        operationType="notaConstatareDiferente",
                        endDate = endDate,
                        daysDelta = daysDelta,
                        )

        if doExportSupplyOrders:
            for branch in branches:
                getGestoDocuments(
                        baseURL = baseURL,
                        branch = branch,
                        operationType="supplyOrder",
                        work_date = workdate
                        )

        if doImportAvize:
            importAvize(
                    baseURL = baseURL,
                    date = endDate,
                    )

        if doImportFacturiIntrare:
            importaFacturiIntrare(
                baseURL=baseURL,
                date=endDate
            )

        if doExportComenziGest:
            exportComenziGest(
                    baseURL = baseURL,
                    date = endDate,
                    interval = doExportComenziGest
                    )

        # ordinea e importanta
        for branch in branches:
            logger.info("Working with branch: {}".format(branch))

            if doGenerateIntrariDinProductie:
                ret = generateIntrariDinProductie(
                        baseURL = baseURL,
                        branch = branch,
                        date = endDate,
                        doVerify = doVerify,
                        )

                if ret == False:
                    # verification failed
                    continue

            if doGenerateWorkOrders:
                ret = generateWorkOrders(
                        baseURL = baseURL,
                        branch = branch,
                        date = endDate,
                        doVerify = doVerify,
                        )
                if ret == False:
                    # verification failed
                    continue

            if doExportSummaryTransfers:
                exportSummaryTransfers(
                        baseURL = baseURL,
                        branch = branch,
                        date = endDate,
                        )

            if doExportSummaryBonDeConsum:
                exportSummaryBonDeConsum(
                        baseURL = baseURL,
                        branch = branch,
                        date = endDate,
                        )

            if doGenerateMonetare:
                generateMonetare(
                        baseURL = baseURL,
                        branch = branch,
                        date = endDate,
                        )

        if branches_monetare != ['']:
            for branch in branches_monetare:
                if doGenerateMonetare:
                    generateMonetare(
                            baseURL = baseURL,
                            branch = branch,
                            date = endDate,
                            )

        # Send mail with new products and partners
        winmentor.sendNewProductsMail()
        winmentor.sendPartnersMail()
        winmentor.sendIncorrectWinMentorProductsMail()
        winmentor.sendComenziWithProblemsMail()

        # marcajul curatarii jurnalelor: doar o rulare care nu face decat exportul din Gesto si
        # a aflat de la Gesto, la toate cererile, ca nu are nimic de exportat
        if only_gesto_export_requested(opts) and gesto_results and all(result is True for result in gesto_results):
            log_nothing_to_export(opts)

        result = run_result(gesto_results)

        if result is not None:
            logger.info(result)

        return settings.EXIT_OK

    except Exception as e:
        print(repr(e))
        if logger is not None:
            logger.exception(repr(e))
        util.newException(e)

    finally:
        # eliberarea referintei COM cat timp procesul e inca sanatos; la teardown-ul
        # interpretorului ordinea nu mai e a noastra, iar serverul ramane in urma
        if winmentor is not None:
            winmentor.close()

        if logger is not None:
            logger.info("END")
            logger.info("<<< {}() - duration = {}".format(inspect.stack()[0][3], dt.now() - start))

    return settings.EXIT_ERROR


if __name__ == "__main__":
    exit_code = main()

    if exit_code == settings.EXIT_OK:
        logger.info(settings.TASK_FINISHED)

    sys.exit(exit_code)
