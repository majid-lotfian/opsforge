"""Complete source passages; no silent truncation."""
import json

def source_excerpts(row, comments):
    fields = [("title", row["title"]), ("body", row["body"])]
    fields += [(f"comment_{c.get('comment_id', i)}", c.get("body")) for i,c in enumerate(comments)]
    result = {}
    for field, value in fields:
        value = str(value or "")
        for offset in range(0, len(value), 600):
            result[f"{field}:{offset}"] = value[offset:offset+600]
    return result

def evidence_batches(excerpts, byte_budget=48000):
    """Conservative serialized UTF-8 byte budget, not an exact token count."""
    if byte_budget < 4096:
        raise ValueError("Evidence budget too small")
    batch = {}
    for key, value in excerpts.items():
        candidate = {**batch, key: value}
        if len(json.dumps(candidate, ensure_ascii=False).encode("utf-8")) > byte_budget:
            if not batch:
                raise ValueError("Single excerpt exceeds budget")
            yield batch
            batch = {key: value}
        else:
            batch = candidate
    if batch:
        yield batch
