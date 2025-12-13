import uuid
from app.database_tenant import get_tenant_db
from app.models_tenant import Session, Message

def handle_chat(company_id: int, user_message: str, session_id: str | None):
    tenant_db = get_tenant_db(company_id)

    if not session_id:
        session_id = str(uuid.uuid4())
        tenant_db.add(Session(id=session_id))
        tenant_db.commit()

    tenant_db.add(Message(
        session_id=session_id,
        sender="user",
        message=user_message
    ))

    bot_reply = "Thanks! Your message has been received."

    tenant_db.add(Message(
        session_id=session_id,
        sender="bot",
        message=bot_reply
    ))

    tenant_db.commit()
    tenant_db.close()

    return bot_reply, session_id
