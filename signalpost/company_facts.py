"""Public brand and general company contacts on an already verified website."""

import html
import json
import re
from collections import defaultdict
from urllib.parse import unquote, urlsplit

from .content import is_organisation
from .net import host_of
from .web import LEGAL, same_site, stated_numbers, words


CONTACT_PATH = re.compile(
    r"(?:(?:[a-z]{2}(?:-[a-z]{2})?)/)?(?:kontakt|kontakt-oss|contact|contact-us|om-oss|about|about-us|impressum)/?",
    re.I,
)
THIRD_PARTY = re.compile(
    r"\b(?:webdesign|webbyrå|website by|utviklet av|designet av|levert av|revisor|auditor|"
    r"accountant|regnskapsfører|leverandør|supplier|avdeling|branch|franchise|bookingagent)\b",
    re.I,
)
SWITCHBOARD = re.compile(r"\b(?:sentralbord|hovednummer|main office|switchboard|main phone)\b", re.I)
GENERAL_MAILBOX = re.compile(
    r"(?:post|postmottak|firmapost|info|kontakt|contact|hello|hei|office|kundeservice|customerservice)"
    r"@[a-z0-9-]+(?:\.[a-z0-9-]+)+",
    re.I,
)
ORG_NUMBER = re.compile(r"(?<!\d)\d{3}[ .\u00a0]?\d{3}[ .\u00a0]?\d{3}(?!\d)")
BRAND_NOISE = re.compile(
    r"^(?:hjem|home|forside|startside|kontakt|contact|velkommen\b.*|welcome\b.*|untitled)$",
    re.I,
)


def _same_page(url, reference):
    return same_site(url, reference) and urlsplit(url).path.rstrip("/") == urlsplit(reference).path.rstrip("/")


def _general_email(value, site_url):
    address = value.removeprefix("mailto:").casefold()
    if GENERAL_MAILBOX.fullmatch(address) and host_of("https://" + address.split("@")[1]) == host_of(site_url):
        return address
    return None


def _phone(value):
    if not re.fullmatch(r"(?:(?:\+|00)47[ .-]*)?(?:\d[ .-]*){8}", value):
        return None
    digits = re.sub(r"\D", "", value)[-8:]
    return "+47" + digits if digits[0] in "2345679" else None


def _brand(item, legal):
    for key in ("alternateName", "name"):
        value = item.get(key)
        if not isinstance(value, str):
            continue
        value = " ".join(value.split())
        tokens = words(value)
        if (
            not 2 <= len(value) <= 80 or not tokens or BRAND_NOISE.fullmatch(value)
            or re.search(r"[|:<>@]|\s[-–—]\s", value)
            or "".join(tokens) == "".join(legal)
            or tokens[-1] in LEGAL
        ):
            continue
        return value
    return None


def _structured_facts(page, site_url, org, legal, is_home):
    for item, span in page.structured():
        if not is_organisation(item) or item.get("branchOf") or len(span) > 12000:
            continue
        identifiers = json.dumps([item.get(key) for key in ("taxID", "vatID", "identifier")], ensure_ascii=False)
        orgs = {re.sub(r"\D", "", match.group()) for match in ORG_NUMBER.finditer(identifiers)}
        legal_name = item.get("legalName")
        identity = legal_name or item.get("name")
        name_matches = isinstance(identity, str) and words(identity) == legal
        url = item.get("url")
        if url and (not isinstance(url, str) or not _same_page(url, site_url)):
            continue
        if orgs:
            if orgs != {org} or (legal_name and not name_matches):
                continue
            if not any(re.sub(r"\D", "", m.group()) == org for m in ORG_NUMBER.finditer(span)):
                continue
        elif not (name_matches and url and legal and legal[-1] in LEGAL):
            continue

        source = html.unescape(span)
        if not orgs and identity.casefold() not in source.casefold():
            continue
        if is_home:
            brand = _brand(item, legal)
            if brand and brand in source:
                yield "public_brand_name", brand, span, "company_organisation_markup"
        for field, key in (("website_email", "email"), ("website_phone", "telephone")):
            raw = item.get(key)
            if not isinstance(raw, str) or raw not in source or THIRD_PARTY.search(raw):
                continue
            value = _general_email(raw.strip(), site_url) if key == "email" else _phone(raw.strip())
            if value:
                yield field, value, span, "company_organisation_markup"


def _linked_contacts(page, site_url, org):
    for node in page.root.all({"a"}):
        href = node.attrs.get("href") or ""
        scheme, _, target = href.partition(":")
        scheme = scheme.lower()
        if scheme not in {"mailto", "tel"}:
            continue
        target = unquote(target.split("?", 1)[0]).strip()
        value = _general_email(target, site_url) if scheme == "mailto" else _phone(target)
        if not value:
            continue
        # Require local legal attribution and prefer the smallest containing
        # element. A company footer cannot attribute links in unrelated cards.
        current = node.parent
        while current and current.tag not in {"main", "body", "html", "document"} and current.end - current.start <= 1800:
            label = current.text()
            attrs = " ".join(str(current.attrs.get(key) or "") for key in ("id", "class", "aria-label"))
            if THIRD_PARTY.search(label + " " + attrs) or current.tag in {"nav", "article", "blockquote"}:
                break
            if stated_numbers(label) == {org}:
                if scheme == "mailto" or _is_switchboard(node):
                    field = "website_email" if scheme == "mailto" else "website_phone"
                    yield field, value, page.span(current), "company_legal_contact_link"
                break
            current = current.parent


def _is_switchboard(node):
    if SWITCHBOARD.search(node.text()):
        return True
    parent = node.parent
    if parent.tag not in {"p", "li", "span", "div"} or len(parent.text()) > 100:
        return False
    if not SWITCHBOARD.search(parent.text()):
        return False
    return sum((a.attrs.get("href") or "").lower().startswith("tel:") for a in parent.all({"a"})) == 1


def add_company_facts(profile, page, record, *, home):
    """Publish unambiguous values from the verified landing and contact pages."""
    site_url = home.response.url
    url = page.response.url
    if not same_site(url, site_url):
        return
    is_home = _same_page(url, site_url)
    # Branch-specific landings can share their domain and structured metadata
    # with other entities. General contact claims require a site front door.
    if urlsplit(site_url).path.strip("/") and not re.fullmatch(
        r"(?:[a-z]{2}(?:-[a-z]{2})?|index\.html)", urlsplit(site_url).path.strip("/"), re.I
    ):
        return
    if not is_home and not CONTACT_PATH.fullmatch(urlsplit(url).path.strip("/")):
        return
    org = str(record["organisasjonsnummer"])
    if stated_numbers(page.root.text()) - {org}:
        return

    candidates = defaultdict(dict)
    legal = words(record.get("navn"))
    for facts in (_structured_facts(page, site_url, org, legal, is_home), _linked_contacts(page, site_url, org)):
        for field, value, span, method in facts:
            candidates[field].setdefault(value, (span, method))
    for field, values in candidates.items():
        if len(values) != 1 or any(c["field"] == field and c["availability"] == "available" for c in profile.data["claims"]):
            continue
        (value, (span, method)), = values.items()
        profile.add(field, value, page.response, span, "company_owned", confidence=.95, method=method)
