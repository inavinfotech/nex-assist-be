import secrets

def generate_api_key():
    return "nb_" + secrets.token_hex(16)
