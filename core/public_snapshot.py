"""Format the public catalog independently of models or app initialization."""
import json


PATH = "public-catalog/v1/current.json"
MAX_BYTES = 512 * 1024
PROMOTION_PAGES = {"promotions.html", "promotion-detail.html"}


def parse_snapshot(body):
    if len(body) > MAX_BYTES:
        raise ValueError("Public catalog exceeds size limit.")
    data, offers = json.loads(body)
    if (not isinstance(data, dict) or not isinstance(offers, dict)
            or set(data) != {"services", "products", "staff", "relations"}
            or not all(isinstance(rows, list) for rows in data.values())
            or not isinstance(offers.get("items"), list)
            or not isinstance(offers.get("expiringWithinDays"), int)
            or any(not isinstance(offer, dict)
                   or not isinstance(offer.get("startDate"), str)
                   or not isinstance(offer.get("endDate"), str) for offer in offers["items"])):
        raise ValueError("Invalid public catalog schema.")
    return data, offers


def active_offers(offers, date):
    return {**offers, "referenceDate": date,
            "items": [offer for offer in offers["items"] if offer["startDate"] <= date <= offer["endDate"]]}


def page_offers(offers, page):
    if page in PROMOTION_PAGES:
        return offers
    return {**offers, "items": [{k: v for k, v in item.items() if k != "discountType"}
                               for item in offers["items"]]}
