import uuid
from app.database_tenant import get_tenant_db
from app.models_tenant import Session, Message
from sqlalchemy.orm import Session as DBSession
from app.services.ai_service import generate_ai_reply

def get_session_messages(
    tenant_db: DBSession,
    session_id: str,
    limit: int = 10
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

def handle_chat(company_id, chatbot_id, message, session_id):
    tenant_db = get_tenant_db(company_id)

    session = None

    if session_id:
        print(Session.id)
        print(session_id)
        session = (
            tenant_db.query(Session)
            .filter(Session.id == session_id)
            .first()
        )
        print(session)

    if not session:
        session_id = str(uuid.uuid4())
        tenant_db.add(Session(id=session_id))
        tenant_db.commit()


    history = get_session_messages(tenant_db, session_id)

    system_prompt = (
        tenant_db.query(Chatbot.system_prompt)
        if False else "You are a helpful support assistant."
    )

    ai_reply = generate_ai_reply(system_prompt, history + [
        {"role": "user", "content": message}
    ])

    tenant_db.add(Message(session_id=session_id, sender="user", message=message))
    tenant_db.add(Message(session_id=session_id, sender="bot", message=ai_reply))
    tenant_db.commit()
    tenant_db.close()

    return ai_reply, session_id