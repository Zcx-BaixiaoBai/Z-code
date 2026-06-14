"""Reusable helpers for the audit script (loaded via exec)."""
def ensure_no_modal(page, max_wait_ms=2000):
    """If a modal is open, dismiss it via Cancel button or Escape."""
    try:
        if page.locator('.modal-overlay, [role=dialog]').count() == 0:
            return
        # Prefer clicking Cancel button (safer than confirming destructive)
        try:
            cancel = page.locator('.modal-actions .btn-secondary, [role=dialog] button:has-text("Cancel")').first
            if cancel.is_visible(timeout=500):
                cancel.click()
            else:
                raise RuntimeError('no cancel')
        except Exception:
            page.keyboard.press('Escape')
        page.wait_for_selector('.modal-overlay, [role=dialog]', state='detached', timeout=max_wait_ms)
    except Exception:
        # Last resort
        try:
            page.keyboard.press('Escape')
            page.wait_for_timeout(300)
        except Exception:
            pass
