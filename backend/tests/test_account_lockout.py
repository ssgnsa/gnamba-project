"""Tests de verrouillage des comptes (EGS-FONCIER-SECURITY-01).

Couvre :
- 5 échecs de connexion => compte verrouillé
- 6ème échec => toujours verrouillé
- échec après expiration de la fenêtre => compte déverrouillé
- connexion réussie => efface les échecs
- identification par user_id + IP
"""

from datetime import datetime, timedelta, timezone

from app.infrastructure.auth_state_repository import (
    InMemoryAuthStateRepository,
    LOCKOUT_DURATION_SECONDS,
    LOCKOUT_THRESHOLD,
)


def _repo() -> InMemoryAuthStateRepository:
    return InMemoryAuthStateRepository()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def test_lockout_apres_5_echecs():
    """À partir de 5 échecs dans la fenêtre, le compte est verrouillé."""
    repo = _repo()
    user_id = "user-1"
    ip = "10.0.0.1"

    for _ in range(LOCKOUT_THRESHOLD):
        repo.increment_login_failure(user_id, ip)

    assert repo.is_account_locked(user_id, ip), "Le compte doit être verrouillé après 5 échecs"


def test_lockout_pas_apres_4_echecs():
    """Moins de 5 échecs ne verrouille pas le compte."""
    repo = _repo()
    for _ in range(LOCKOUT_THRESHOLD - 1):
        repo.increment_login_failure("user-1", "10.0.0.1")

    assert not repo.is_account_locked("user-1", "10.0.0.1")


def test_lockout_6eme_echec_toujours_verrouille():
    """Le 6ème échec maintient le verrouillage."""
    repo = _repo()
    for _ in range(LOCKOUT_THRESHOLD + 1):
        repo.increment_login_failure("user-1", "10.0.0.1")

    assert repo.is_account_locked("user-1", "10.0.0.1")


def test_echecs_expirés_quand_fenetre_depassee():
    """Les échecs plus anciens que la fenêtre ne comptent plus."""
    repo = _repo()
    old = _now() - timedelta(seconds=LOCKOUT_DURATION_SECONDS + 10)

    repo.rate_events = [
        ("login_attempt_lockout", repo._lockout_identifier("user-1", "10.0.0.1"), old)
        for _ in range(LOCKOUT_THRESHOLD)
    ]

    assert not repo.is_account_locked("user-1", "10.0.0.1")


def test_connexion_reussie_efface_echecs():
    """Une connexion réussie efface tous les échecs enregistrés."""
    repo = _repo()
    user_id = "user-1"
    ip = "10.0.0.1"

    for _ in range(LOCKOUT_THRESHOLD):
        repo.increment_login_failure(user_id, ip)
    assert repo.is_account_locked(user_id, ip)

    repo.clear_login_failures(user_id, ip)
    assert not repo.is_account_locked(user_id, ip)


def test_identifiant_verrouillage_utilisateur_plus_ip():
    """Le verrouillage est spécifique au couple (user_id, IP)."""
    repo = _repo()

    # 5 échecs pour user-1 sur IP A
    for _ in range(LOCKOUT_THRESHOLD):
        repo.increment_login_failure("user-1", "10.0.0.1")

    assert repo.is_account_locked("user-1", "10.0.0.1")
    # user-1 sur IP B n'est pas verrouillé
    assert not repo.is_account_locked("user-1", "10.0.0.2")
    # user-2 sur IP A n'est pas verrouillé
    assert not repo.is_account_locked("user-2", "10.0.0.1")


def test_increment_retourne_compteur():
    """increment_login_failure retourne le nouveau compteur d'échecs."""
    repo = _repo()
    assert repo.increment_login_failure("user-1", "10.0.0.1") == 1
    assert repo.increment_login_failure("user-1", "10.0.0.1") == 2
    assert repo.increment_login_failure("user-1", "10.0.0.1") == 3
