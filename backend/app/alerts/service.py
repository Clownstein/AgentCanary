from sqlalchemy.orm import Session

from ..models import Alert
from ..timeutils import utcnow


def transition_alert(db: Session, alert: Alert, status: str) -> Alert:
    alert.status = status
    if status == "resolved" and alert.resolved_at is None:
        alert.resolved_at = utcnow()
    if status != "resolved":
        alert.resolved_at = None
    db.flush()
    return alert
