# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

from genlayer import *
import hashlib
import json
import re


MAX_RESPONSE_LENGTH = 24000


def _json(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _clean_keyword(value: str) -> str:
    if not isinstance(value, str):
        raise gl.vm.UserError("Search term must be text")

    keyword = " ".join(value.strip().split())
    if not keyword or len(keyword) > 40:
        raise gl.vm.UserError("Enter a search term between 1 and 40 characters")

    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 -]*", keyword) is None:
        raise gl.vm.UserError(
            "Search term may contain only English letters, numbers, spaces, and hyphens"
        )

    return keyword


def _extract_recall(payload_text: str, keyword: str):
    if (
        not isinstance(payload_text, str)
        or not payload_text.strip()
        or len(payload_text) > MAX_RESPONSE_LENGTH
    ):
        return None

    try:
        payload = json.loads(payload_text)
    except Exception:
        return None

    if not isinstance(payload, dict):
        return None

    api_error = payload.get("error")
    if isinstance(api_error, dict):
        if api_error.get("message") == "No matches found!":
            return {
                "status": "NO_MATCH",
                "keyword": keyword,
            }
        return None

    meta = payload.get("meta")
    if not isinstance(meta, dict):
        return None

    api_last_updated = meta.get("last_updated")
    if (
        not isinstance(api_last_updated, str)
        or re.fullmatch(r"\d{4}-\d{2}-\d{2}", api_last_updated) is None
    ):
        return None

    result_meta = meta.get("results")
    if not isinstance(result_meta, dict):
        return None

    total = result_meta.get("total")
    if isinstance(total, bool) or not isinstance(total, int) or total < 0:
        return None

    results = payload.get("results")
    if not isinstance(results, list):
        return None

    if total == 0 and not results:
        return {
            "status": "NO_MATCH",
            "keyword": keyword,
            "api_last_updated": api_last_updated,
            "results_total": 0,
        }

    if not results or not isinstance(results[0], dict):
        return None

    entry = results[0]
    required_fields = (
        "recall_number",
        "report_date",
        "classification",
        "recalling_firm",
        "product_description",
        "reason_for_recall",
        "status",
    )

    extracted = {}
    for field in required_fields:
        value = entry.get(field)
        if not isinstance(value, str) or not value.strip():
            return None
        extracted[field] = value.strip()

    report_date = extracted["report_date"]
    if re.fullmatch(r"\d{8}", report_date) is None:
        return None

    country = entry.get("country", "")
    distribution_pattern = entry.get("distribution_pattern", "")

    if not isinstance(country, str):
        return None
    if not isinstance(distribution_pattern, str):
        return None

    return {
        "status": "FOUND",
        "keyword": keyword,
        "api_last_updated": api_last_updated,
        "results_total": total,
        "recall_number": extracted["recall_number"],
        "report_date": report_date,
        "classification": extracted["classification"],
        "recalling_firm": extracted["recalling_firm"],
        "product_description": extracted["product_description"],
        "reason_for_recall": extracted["reason_for_recall"],
        "recall_status": extracted["status"],
        "country": country.strip(),
        "distribution_pattern": distribution_pattern.strip(),
    }


class RecallRadar(gl.Contract):
    record_count: u256
    records: TreeMap[u256, str]

    def __init__(self):
        self.record_count = 0
        self.records = TreeMap()

    @gl.public.write
    def record_search(self, search_term: str) -> u256:
        keyword = _clean_keyword(search_term)

        encoded_keyword = keyword.replace(" ", "%20")
        source_url = (
            "https://api.fda.gov/food/enforcement.json"
            "?search=product_description:%22"
            + encoded_keyword
            + "%22&limit=1&sort=report_date:desc"
        )

        def evaluate_source() -> str:
            try:
                response = gl.nondet.web.get(source_url)
                response_text = response.body.decode("utf-8")
            except Exception:
                return _json({"status": "SOURCE_UNAVAILABLE"})

            recall = _extract_recall(response_text, keyword)
            if recall is None:
                return _json({"status": "EXTRACTION_UNCLEAR"})

            recall["source_sha256"] = hashlib.sha256(
                response_text.encode("utf-8")
            ).hexdigest()

            return _json(recall)

        principle = (
            "Independently inspect the returned openFDA food enforcement JSON. "
            "Both results must agree on status and search keyword. For FOUND, "
            "require exact agreement on API last-updated date, total result count, "
            "recall number, report date, classification, recalling firm, product "
            "description, reason for recall, recall status, country, and distribution "
            "pattern. For NO_MATCH, require agreement on the keyword and, when "
            "present, API last-updated date and zero result count. Ignore response "
            "hash differences only when all required facts agree. Do not infer that "
            "an unlisted product is recall-free."
        )

        consensus_output = gl.eq_principle.prompt_comparative(
            evaluate_source,
            principle=principle,
        )

        try:
            if isinstance(consensus_output, str):
                observed = json.loads(consensus_output)
            elif isinstance(consensus_output, dict):
                observed = consensus_output
            else:
                observed = {"status": "EXTRACTION_UNCLEAR"}
        except Exception:
            observed = {"status": "EXTRACTION_UNCLEAR"}

        status = "UNCLEAR"
        api_last_updated = ""
        results_total = None
        recall_number = ""
        report_date = ""
        classification = ""
        recalling_firm = ""
        product_description = ""
        reason_for_recall = ""
        recall_status = ""
        country = ""
        distribution_pattern = ""
        source_sha256 = ""

        if isinstance(observed, dict):
            observed_status = observed.get("status")

            if observed_status == "SOURCE_UNAVAILABLE":
                status = "SOURCE_UNAVAILABLE"

            elif (
                observed_status == "NO_MATCH"
                and observed.get("keyword") == keyword
            ):
                status = "NO_MATCH"
                api_last_updated = observed.get("api_last_updated", "")
                results_total = observed.get("results_total")

            elif (
                observed_status == "FOUND"
                and observed.get("keyword") == keyword
                and isinstance(observed.get("api_last_updated"), str)
                and isinstance(observed.get("results_total"), int)
                and not isinstance(observed.get("results_total"), bool)
                and observed.get("results_total") > 0
                and isinstance(observed.get("recall_number"), str)
                and isinstance(observed.get("report_date"), str)
                and isinstance(observed.get("classification"), str)
                and isinstance(observed.get("recalling_firm"), str)
                and isinstance(observed.get("product_description"), str)
                and isinstance(observed.get("reason_for_recall"), str)
                and isinstance(observed.get("recall_status"), str)
                and isinstance(observed.get("country"), str)
                and isinstance(observed.get("distribution_pattern"), str)
            ):
                status = "FOUND"
                api_last_updated = observed.get("api_last_updated", "")
                results_total = observed.get("results_total")
                recall_number = observed.get("recall_number", "")
                report_date = observed.get("report_date", "")
                classification = observed.get("classification", "")
                recalling_firm = observed.get("recalling_firm", "")
                product_description = observed.get("product_description", "")
                reason_for_recall = observed.get("reason_for_recall", "")
                recall_status = observed.get("recall_status", "")
                country = observed.get("country", "")
                distribution_pattern = observed.get("distribution_pattern", "")
                source_sha256 = observed.get("source_sha256", "")

        record_id = self.record_count
        record = {
            "id": int(record_id),
            "status": status,
            "search_term": keyword,
            "api_last_updated": api_last_updated,
            "results_total": results_total,
            "recall_number": recall_number,
            "report_date": report_date,
            "classification": classification,
            "recalling_firm": recalling_firm,
            "product_description": product_description,
            "reason_for_recall": reason_for_recall,
            "recall_status": recall_status,
            "country": country,
            "distribution_pattern": distribution_pattern,
            "source_name": "openFDA Food Enforcement",
            "source_url": source_url,
            "source_sha256": source_sha256,
            "notice": (
                "openFDA food enforcement data covers reported US records and may "
                "be incomplete or unvalidated. A NO_MATCH result does not establish "
                "that a product is recall-free. Check current official recall notices "
                "and product packaging. This record is informational and is not "
                "medical, legal, or food-safety advice."
            ),
        }

        self.records[record_id] = _json(record)
        self.record_count += 1
        return record_id

    @gl.public.view
    def get_record(self, record_id: u256) -> str:
        return self.records.get(record_id, "")

    @gl.public.view
    def get_record_count(self) -> u256:
        return self.record_count
