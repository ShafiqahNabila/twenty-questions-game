import json
import re

from twenty import rules


def secret_in(system: str) -> str:
    found = re.search(r"The secret is ([a-z ]+)\.", system)
    name = found.group(1).strip() if found else ""
    for secret in rules.SECRETS:
        if secret["name"] == name:
            return secret["id"]
    return rules.SECRETS[0]["id"]


def reply(system: str, user: str) -> str:
    secret_id = secret_in(system)
    if "one sentence hint" in system:
        return json.dumps({"hint": rules.fallback_hint(secret_id)})
    return json.dumps({"answer": rules.practice_answer(secret_id, user)})
