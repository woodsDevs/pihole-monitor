from monitor import entropy, is_suspicious_domain

def test_random_label_scores_high():
    assert entropy("xk9q2vj8zpl3mw") > 3.5

def test_normal_domain_not_flagged():
    assert not is_suspicious_domain("google.com")

def test_random_domain_flagged():
    assert is_suspicious_domain("xk9q2vj8zpl3mw.com")