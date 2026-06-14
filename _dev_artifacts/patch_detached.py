import re
path = r"C:\Users\22481\Documents\Z-code\backend\app\services\model_gateway_service.py"
src = open(path, encoding="utf-8").read()
old = '''def _load_rules(db: Session) -> List[GatewayKeyword]:
    """Return all enabled keywords. A short TTL cache keeps the hot path
    cheap while still letting config changes show up within ~5s."""
    cache_key = "_all_"
    now = time.time()
    with _CACHE_LOCK:
        cached = _RULE_CACHE.get(cache_key)
        if cached and now - cached[0] < _CACHE_TTL:
            return list(cached[1])
    rows = db.query(GatewayKeyword).filter(GatewayKeyword.enabled == 1).all()
    with _CACHE_LOCK:
        _RULE_CACHE[cache_key] = (now, list(rows))
    return list(rows)'''
new = '''# v9-B22: snapshot keyword fields into plain dicts at cache time so that
# accessing them never triggers a DetachedInstanceError after the originating
# session closes (expire_on_commit would otherwise try to lazy-load).
_CACHED_FIELDS = ("id", "name", "patterns", "intercept", "semantic",
                  "context_window", "action")


def _load_rules(db: Session) -> List[Dict[str, Any]]:
    """Return all enabled keywords as plain dicts. A short TTL cache keeps
    the hot path cheap while still letting config changes show up within ~5s.
    Returns dicts (not ORM objects) so attribute access works across sessions.
    """
    cache_key = "_all_"
    now = time.time()
    with _CACHE_LOCK:
        cached = _RULE_CACHE.get(cache_key)
        if cached and now - cached[0] < _CACHE_TTL:
            return list(cached[1])
    rows = db.query(GatewayKeyword).filter(GatewayKeyword.enabled == 1).all()
    snapshots = [{f: getattr(r, f) for f in _CACHED_FIELDS} for r in rows]
    with _CACHE_LOCK:
        _RULE_CACHE[cache_key] = (now, list(snapshots))
    return list(snapshots)'''
if old not in src:
    print("OLD NOT FOUND")
else:
    src = src.replace(old, new)
    # Also update the inspect() loop that uses kw.<attr> to use kw["<attr>"]
    inspect_block_old = '''    for kw in rules:
        patterns = list(kw.patterns or [])
        for pat in patterns:
            matched, snippet = _matches_pattern(pat, text_lower)
            if not matched:
                continue
            # find char offset of the snippet for semantic windowing
            offset = text_lower.find(snippet.lower()) if snippet else -1
            detections.append(
                Detection(
                    keyword_id=str(kw.id),
                    keyword_name=kw.name,
                    detection_type="exact",
                    intercepted=bool(kw.intercept),
                    matched_text=(snippet or "")[:200],
                    context_excerpt=full_text[max(0, offset - 80) : offset + len(snippet or "") + 80][:400]
                    if offset >= 0
                    else "",
                    confidence=1.0,
                    action=kw.action or "block",
                )
            )
            if kw.intercept:
                block_reasons.append(f"{kw.name}: matched '{snippet}' (exact)")

            if kw.is_semantic and offset >= 0:
                _window, excerpt, conf = _semantic_context(full_text, offset, len(snippet or ""), int(kw.context_window or 0))
                if conf >= 0.5:
                    detections.append(
                        Detection(
                            keyword_id=str(kw.id),
                            keyword_name=kw.name,
                            detection_type="semantic",
                            intercepted=bool(kw.intercept),
                            matched_text=(snippet or "")[:200],
                            context_excerpt=excerpt,
                            confidence=conf,
                            action=kw.action or "block",
                        )
                    )
                    if kw.intercept:
                        block_reasons.append(
                            f"{kw.name}: contextual match around '{snippet}' (conf {conf:.2f})"
                        )'''
    inspect_block_new = '''    for kw in rules:
        patterns = list(kw.get("patterns") or [])
        for pat in patterns:
            matched, snippet = _matches_pattern(pat, text_lower)
            if not matched:
                continue
            # find char offset of the snippet for semantic windowing
            offset = text_lower.find(snippet.lower()) if snippet else -1
            kw_id = str(kw.get("id"))
            kw_name = kw.get("name") or ""
            kw_intercept = bool(kw.get("intercept"))
            kw_action = kw.get("action") or "block"
            kw_semantic = bool(kw.get("semantic"))
            kw_window = int(kw.get("context_window") or 0)
            detections.append(
                Detection(
                    keyword_id=kw_id,
                    keyword_name=kw_name,
                    detection_type="exact",
                    intercepted=kw_intercept,
                    matched_text=(snippet or "")[:200],
                    context_excerpt=full_text[max(0, offset - 80) : offset + len(snippet or "") + 80][:400]
                    if offset >= 0
                    else "",
                    confidence=1.0,
                    action=kw_action,
                )
            )
            if kw_intercept:
                block_reasons.append(f"{kw_name}: matched '{snippet}' (exact)")

            if kw_semantic and offset >= 0:
                _window, excerpt, conf = _semantic_context(full_text, offset, len(snippet or ""), kw_window)
                if conf >= 0.5:
                    detections.append(
                        Detection(
                            keyword_id=kw_id,
                            keyword_name=kw_name,
                            detection_type="semantic",
                            intercepted=kw_intercept,
                            matched_text=(snippet or "")[:200],
                            context_excerpt=excerpt,
                            confidence=conf,
                            action=kw_action,
                        )
                    )
                    if kw_intercept:
                        block_reasons.append(
                            f"{kw_name}: contextual match around '{snippet}' (conf {conf:.2f})"
                        )'''
    if inspect_block_old in src:
        src = src.replace(inspect_block_old, inspect_block_new)
        print("inspect block updated")
    else:
        print("inspect block OLD not found")
    open(path, "w", encoding="utf-8").write(src)
    print("OK")
