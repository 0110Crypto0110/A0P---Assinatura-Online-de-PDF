from app.core.passwords import check_policy, hash_password, verify_password


def test_policy_accepts_strong_password():
    assert check_policy("Abcdef123456!") == []


def test_policy_rejects_weak_password():
    assert len(check_policy("curta")) >= 4


def test_argon2id_hash_and_verify():
    h = hash_password("Abcdef123456!")
    assert h.startswith("$argon2id$") and "m=65536,t=3,p=4" in h
    assert verify_password(h, "Abcdef123456!")
    assert not verify_password(h, "outra")
