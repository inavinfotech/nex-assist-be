import uuid
from app.database_tenant import get_tenant_db
from app.models_tenant import Session, Message
from sqlalchemy.orm import Session as DBSession
from app.services.ai_service import generate_ai_reply


def get_session_messages(
    tenant_db: DBSession,
    session_id: str,
    limit: int = 1000
):
    rows = (
        tenant_db.query(Message)
        .filter(Message.session_id == session_id)
        .order_by(Message.created_at.asc())
        .limit(limit)
        .all()
    )

    return [
        {"role": "assistant" if m.sender == "bot" else "user", "content": m.message}
        for m in rows
    ]

def handle_chat(company_id, chatbot_id, system_prompt, message, session_id):
    tenant_db = get_tenant_db(company_id)

    try:
        session = None

        if session_id:
            session = (
                tenant_db.query(Session)
                .filter(Session.id == session_id)
                .first()
            )

        if not session:
            session_id = str(uuid.uuid4())
            session = Session(id=session_id)
            tenant_db.add(session)
            tenant_db.commit()

        history = get_session_messages(tenant_db, session_id)

        system_prompt = system_prompt or "You are a helpful support assistant."
 
        ai_reply = generate_ai_reply(
            system_prompt,
            history + [{"role": "user", "content": message}]
        )

        tenant_db.add(Message(session_id=session_id, sender="user", message=message))
        tenant_db.add(Message(session_id=session_id, sender="bot", message=ai_reply))

        tenant_db.commit()
        return ai_reply, session_id

    except Exception:
        tenant_db.rollback()
        raise

    finally:
        tenant_db.close()

