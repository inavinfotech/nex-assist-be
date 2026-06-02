import secrets

def generate_api_key():
    return "na_" + secrets.token_hex(16)
