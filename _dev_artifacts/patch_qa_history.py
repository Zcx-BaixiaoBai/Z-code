# Add get_user_history method to QAService
import os
path = r"C:\Users\22481\Documents\Z-code\backend\app\services\qa_service.py"
src = open(path, encoding="utf-8").read()
old = '''    @staticmethod
    def submit_feedback(db: Session, history_id: str, feedback: str) -> bool:
        """Persist user feedback for a QA history entry. Returns True on success."""
        history = db.query(QAHistory).filter(QAHistory.id == history_id).first()
        if not history:
            return False
        history.feedback = feedback
        db.commit()
        return True'''
new = '''    @staticmethod
    def get_user_history(db: Session, user_id: str, limit: int = 50) -> List[QAHistory]:
        """v9-B9: return recent QA history for the given user, newest first.

        QAPage calls this after a streamed ask to refresh the history sidebar
        and on mount to restore the visible thread. Limit is clamped to 200
        so a fresh load does not pull megabytes of rows.
        """
        from sqlalchemy import desc as _desc
        safe_limit = max(1, min(int(limit or 50), 200))
        return (
            db.query(QAHistory)
            .filter(QAHistory.user_id == str(user_id))
            .order_by(_desc(QAHistory.created_at))
            .limit(safe_limit)
            .all()
        )

    @staticmethod
    def submit_feedback(db: Session, history_id: str, feedback: str) -> bool:
        """Persist user feedback for a QA history entry. Returns True on success."""
        history = db.query(QAHistory).filter(QAHistory.id == history_id).first()
        if not history:
            return False
        history.feedback = feedback
        db.commit()
        return True'''
if old in src:
    src = src.replace(old, new)
    open(path, "w", encoding="utf-8").write(src)
    print("OK")
else:
    print("OLD NOT FOUND")
