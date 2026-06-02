from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.utils.security import decode_access_token

security = HTTPBearer()

def get_current_company(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    token = credentials.credentials

    payload = decode_access_token(token)
    if not payload or "company_id" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )

    return payload["company_id"]


def get_target_company(
    company_id: str | None = None,
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> str:
    token = credentials.credentials
    payload = decode_access_token(token)
    
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )
    
    role = payload.get("role")
    token_company_id = payload.get("company_id")

    if role == "super_admin":
        if company_id is None:
            raise HTTPException(
                status_code=400,
                detail="Super Admin must provide company_id query parameter"
            )
        return company_id

    # Regular Company Admin
    if company_id is not None and str(company_id) != str(token_company_id):
         raise HTTPException(
            status_code=403,
            detail="Cannot access other company's data"
        )
        
    return token_company_id
