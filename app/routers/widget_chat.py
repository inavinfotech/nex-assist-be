from fastapi import APIRouter, Depends, HTTPException, status
from app.schemas.chat import ChatRequest, ChatResponse
from app.dependencies.widget import get_widget_context
from app.services.chat_service import handle_chat
from app.services.rate_limit_service import enforce_rate_limits

router = APIRouter(prefix="/widget/chat", tags=["Widget"])


@router.post("", response_model=ChatResponse)
def chat(
    data: ChatRequest,
    ctx: dict = Depends(get_widget_context)
):
    try:

        if not ctx["company"].is_active:
            raise HTTPException(
                status_code=403,
                detail="Company suspended"
            )


        session_key = data.session_id or f"anon-{ctx['request'].client.host}"

        enforce_rate_limits(
            ctx["master_db"],
            company_id=ctx["company_id"],
            session_id=session_key
        )


        reply, session_id = handle_chat(
            company=ctx["company"],
            chatbot=ctx["chatbot"],
            message=data.message,
            session_id=data.session_id,
            master_db=ctx["master_db"],
            lead_id=data.lead_id,
        )

        return {
            "reply": reply,
            "session_id": session_id
        }

    except HTTPException as e:
        # pass through credit exhaustion or auth errors
        raise e

    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Chat service error"
        )
