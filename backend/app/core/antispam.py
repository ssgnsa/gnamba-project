from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class InMemoryIpRateLimiter:
    """Small per-process limiter for public forms; requests still fail closed.

    Ce limiteur est volontairement en mémoire et par processus :
    - Aucun état partagé entre workers (un déploiement multi-process doit compter
      sur un reverse-proxy ou un répartiteur de charge pour la répartition).
    - Aucun Redis n'est ajouté : ce composant est destiné aux formulaires publics
      à faible trafic où un garde-fou processus-local suffit. Introduire Redis
      nécessiterait une justification opérationnelle (dépendance d'infrastructure,
      opérations de runbook, capacité de basculement).
    - Le dictionnaire _attempts est borné (MAX_TRACKED_IPS) pour éviter l'épuisement
      de la mémoire sous flood d'IPs distinctes.
    """

    MAX_TRACKED_IPS = 10_000

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._attempts: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, ip_address: str, *, maximum: int, window_seconds: int) -> bool:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            # Éviction proactive des entrées les plus anciennes quand la capacité
            # est atteinte : protège contre l'épuisement mémoire sous flood.
            if len(self._attempts) >= self.MAX_TRACKED_IPS and ip_address not in self._attempts:
                oldest_ip = next(iter(self._attempts))
                del self._attempts[oldest_ip]
            attempts = self._attempts[ip_address]
            while attempts and attempts[0] <= cutoff:
                attempts.popleft()
            if len(attempts) >= maximum:
                return False
            attempts.append(now)
            return True


public_form_limiter = InMemoryIpRateLimiter()
