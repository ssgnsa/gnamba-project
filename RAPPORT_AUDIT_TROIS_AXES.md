# Rapport d'audit — Trois axes (Liens / Formulaires / Anti-spam)

**Projet:** EGS / GNAMBA ERP  
**Date:** 2026-11-18  
**Branche:** refonte/foncier-v2  
**Statut global:** PARTIELLEMENT CONFORME

---

## A. Liens

### Inventaire des liens internes

Tous les liens de navigation publics utilisent `PUBLIC_PAGE_PATHS` (src/lib/publicRoutes.ts) qui mappe chaque page vers un chemin valide :

| Page | Chemin | Présent dans PUBLIC_PAGE_PATHS |
|------|--------|-------------------------------|
| Accueil | `/` | Oui |
| À propos | `/a-propos` | Oui |
| Nos services | `/services` | Oui |
| Immobilier | `/immobilier` | Oui |
| Foncier sécurisé | `/foncier` | Oui |
| Lotissement | `/lotissement` | Oui |
| BTP & Construction | `/btp-construction` | Oui |
| Réalisations | `/realisations` | Oui |
| Témoignages | `/temoignages` | Oui |
| Blog | `/blog` | Oui |
| Contact | `/contact` | Oui |
| FAQ | `/faq` | Oui |
| Mentions légales | `/mentions-legales` | Oui |
| Politique de confidentialité | `/confidentialite` | Oui |
| Connexion | `/login` | Oui |
| Vérification attestation | `/verification-attestation` | Oui |
| Lots disponibles | `/lots-disponibles` | Oui |

**Composants audités :**
- `src/components/public/PublicNavbar.tsx` — tous les `href` utilisent `PUBLIC_PAGE_PATHS` (home, about, services, realisations, lots, contact, login)
- `src/components/public/PublicFooter.tsx` — tous les `href` utilisent `PUBLIC_PAGE_PATHS` (services, liens rapides, contact)
- `src/pages/public/PublicContact.tsx` — lien vers `PUBLIC_PAGE_PATHS.confidentialite` dans la case à cocher de consentement

### Liens externes

Tous les liens externes utilisent des protocoles valides et non inventés :
- `mailto:` — contact@gnambaservices.ci, quoteEmail
- `tel:` — +225 07 77 96 01 49 (normalisé sans espaces)
- `https://wa.me/2250777960149` — WhatsApp via `buildWhatsAppUrl()`
- `https://www.google.com/maps/...` — Google Maps via `buildGoogleMapsDirectionsUrl()` / `buildGoogleMapsEmbedUrl()`
- Réseaux sociaux (Facebook, YouTube, LinkedIn, Twitter, Instagram, TikTok) — URLs issues de `settings`, filtrées si vides

### Résultat Axe 1 — Liens: **CONFORME**

Aucun lien cassé détecté. Tous les liens internes pointent vers des routes déclarées dans `PUBLIC_PAGE_PATHS` ou `PUBLIC_PAGE_ALIASES`. Les liens externes utilisent des protocoles standards (mailto:, tel:, https:).

---

## B. Formulaires

### Inventaire des formulaires audités

| Formulaire | Fichier | Champs obligatoires | Validation côté client | Validation côté serveur |
|------------|---------|-------------------|----------------------|------------------------|
| Contact public | `src/pages/public/PublicContact.tsx` | nom, email, message, consent | required attribut + check JS | `/tables/contact_messages` (email, message requis, longueurs) |
| Connexion | `src/pages/public/LoginPage.tsx` | email, password | required attribut + check JS | `/api/v1/auth/login` (pydantic LoginRequest) |
| Mot de passe oublié | `src/pages/public/ForgotPasswordPage.tsx` | email | required attribut + check JS | `/api/v1/auth/password/forgot` |
| Réinitialisation | `src/pages/public/ResetPasswordPage.tsx` | token (≥32), password (≥12), confirm | required attribut + check JS | `/api/v1/auth/password/reset` |
| Demande lot (lead) | `src/pages/public/PublicLots.tsx` | nom, prenom, email, telephone, consent | required attribut + check JS | `/site/vitrine-lot-inquiries` (pydantic PublicLotInquiry) |
| Formulaire visiteur | `src/pages/registre/FormulaireVisiteur.tsx` | nom_complet, numero_piece, telephone, email | inline validation (regex email, téléphone CI) | — |
| Lot foncier (modal) | `src/components/foncier/parts/LotFormModal.tsx` | numéro lot, superficie, propriétaire nom | zod `foncierLotFormSchema` | backend foncier repository |

### Anomalies détectées et corrigées

#### 1. PublicContact.tsx — retour silencieux sans message d'erreur (L187)

**Avant:**
```typescript
if (!form.name || !form.email || !form.message || !consent) return;
```
L'utilisateur clique sur "Envoyer" et rien ne se passe, aucun message d'erreur n'affiché.

**Après:**
```typescript
if (!form.name || !form.email || !form.message || !consent) {
  setError("Veuillez remplir tous les champs obligatoires.");
  return;
}
```

#### 2. ResetPasswordPage.tsx — incohérence longueur minimum (L191)

**Avant:**
```html
<p className="text-xs text-gray-500 mt-1">Minimum 6 caractères</p>
```
La validation réelle (L60) exige 12 caractères. L'affichage disait 6.

**Après:**
```html
<p className="text-xs text-gray-500 mt-1">Minimum 12 caractères</p>
```

#### 3. ForgotPasswordPage.tsx — retour silencieux sans message d'erreur (L32)

**Avant:**
```typescript
if (!email) return;
```

**Après:**
```typescript
if (!email) {
  setError("Veuillez entrer votre adresse email.");
  return;
}
```

#### 4. PublicLots.tsx — retour silencieux si consentement non donné (L324)

**Avant:**
```typescript
if (!selectedLot || !leadConsent) return;
```
Le bouton submit est déjà désactivé quand `!leadConsent`, mais en cas de contournement (console JS), aucun retour n'était affiché.

**Après:**
```typescript
if (!selectedLot || !leadConsent) {
  setError("Veuillez accepter d'être recontacté avant d'envoyer.");
  return;
}
```

### Points de vigilance (non corrigés, relevant du choix d'implémentation)

- **Turnstile CAPTCHA optionnel** (LoginPage L32-35) : activé uniquement si `VITE_ENABLE_TURNSTILE === "true"`. En production sans cette variable, le formulaire de connexion n'a pas de protection CAPTCHA.
- **ForgotPassword** : pas de format de validation email côté client au-delà de `type="email"` (HTML5). Le backend valide via le mailer.
- **Rate limiting client-side uniquement** pour le formulaire de contact (localStorage), contournable. Cependant le serveur applique `public_form_limiter` (5/heure) sur `/tables/contact_messages`.

### Résultat Axe 2 — Formulaires: **PARTIELLEMENT CONFORME**

Les 4 anomalies de retour silencieux (UX) sont corrigées. L'incohérence "6 vs 12 caractères" est corrigée. La validation côté serveur est présente sur tous les formulaires publics. Reste : Turnstile optionnel et rate limiting purement client-side sur le formulaire de contact (compensé côté serveur).

---

## C. Anti-spam

### Mécanismes en place

#### 1. Honeypots

| Formulaire | Champ honeypot | Nom envoyé au serveur | Vérification serveur |
|------------|---------------|----------------------|---------------------|
| Contact public | `website` (input caché) | `_website` | `/tables/contact_messages` rejette si non vide |
| Demande lot | `website` (input caché) | `website` | `/site/vitrine-lot-inquiries` rejette si non vide |
| Lead capture | `website` | `website` | `/site/lead-capture` rejette si non vide |

#### 2. Rate limiting par IP (serveur)

`backend/app/core/antispam.py` — `InMemoryIpRateLimiter` (singleton `public_form_limiter`), fenêtre glissante par processus :

- `/tables/contact_messages` : max 5 / heure par IP
- `/site/vitrine-lot-inquiries` : max 5 / heure par IP
- `/site/lead-capture` : max 5 / heure par IP

#### 3. Vérification de temps de remplissage (anti-bot rapide)

- `/tables/contact_messages` : `elapsed < 2.5s` ou `elapsed > 1h` → rejet (422)
- `/site/vitrine-lot-inquiries` : `elapsed < 2.5s` ou `elapsed > 1h` → rejet (422)

#### 4. Consentement obligatoire

- Contact public : `_consent` doit être `true`
- Demande lot : `consent` doit être `true`
- Lead capture : `consent_text` doit être non vide

#### 5. CAPTCHA (Turnstile)

- LoginPage : `react-turnstile` conditionnel sur `VITE_ENABLE_TURNSTILE === "true"`
- Aucune vérification Turnstile côté serveur dédiée (`apiClient.verifyTurnstile` retourne `{success: true}` par défaut — endpoint backend non implémenté)

#### 6. Contrôles de fichier

Aucun upload de fichier dans les formulaires publics audités (contact, login, forgot, reset, lots). Le formulaire visiteur (`FormulaireVisiteur.tsx`) accepte une photo mais n'est pas dans le périmètre public exposé.

#### 7. Logging / IP derrière proxy

Les routes backend utilisent `request.client.host` pour l'IP. Le cookie de refresh utilise `x-forwarded-proto` pour détecter HTTPS derrière reverse-proxy (`_cookie_is_secure`). Aucun logging d'IP explicite dans les routes de formulaire public.

### Résultat Axe 3 — Anti-spam: **PARTIELLEMENT CONFORME**

Honeypots, rate limiting IP (5/heure), vérification de temps et consentement sont implémentés côté serveur sur tous les formulaires publics. Points faibles : Turnstile optionnel et non vérifié côté serveur, rate limiting client-side uniquement sur le formulaire de contact (compensé par le serveur), absence de logging d'IP dans les routes de formulaire.

---

## D. Fichiers modifiés

| Fichier | Modification | Axe |
|---------|-------------|-----|
| `src/pages/public/PublicContact.tsx` | Ajout `setError("Veuillez remplir tous les champs obligatoires.")` quand nom/email/message/consent manquants | B |
| `src/pages/public/ResetPasswordPage.tsx` | `Minimum 6 caractères` → `Minimum 12 caractères` (cohérence avec validation L60) | B |
| `src/pages/public/ForgotPasswordPage.tsx` | Ajout `setError("Veuillez entrer votre adresse email.")` quand email manquant | B |
| `src/pages/public/PublicLots.tsx` | Ajout `setError("Veuillez accepter d'être recontacté avant d'envoyer.")` quand consentement manquant | B |

Aucun fichier backend modifié. Aucune URL inventée. Aucun secret exposé. Aucune protection de sécurité supprimée.

---

## E. Résultat final

| Axe | Statut | Détail |
|-----|--------|--------|
| **A. Liens** | CONFORME | Tous les liens internes utilisent `PUBLIC_PAGE_PATHS` (chemins déclarés). Aucun lien cassé. Liens externes valides (mailto, tel, https). |
| **B. Formulaires** | PARTIELLEMENT CONFORME | 4 anomalies UX corrigées (retours silencieux + incohérence 6/12 caractères). Validation serveur présente sur tous les formulaires publics. Turnstile optionnel. |
| **C. Anti-spam** | PARTIELLEMENT CONFORME | Honeypots, rate limiting IP (5/h), temps de remplissage, consentement implémentés côté serveur. Turnstile non vérifié côté serveur, rate limiting client-side sur contact (compensé serveur). |

**Statut global: PARTIELLEMENT CONFORME**

### Recommandations (non appliquées, à planifier)

1. Rendre Turnstile obligatoire en production (supprimer le fallback `VITE_ENABLE_TURNSTILE !== "true"`)
2. Implémenter une vérification Turnstile côté serveur (`/auth/verify-turnstile`)
3. Ajouter un rate limiting serveur sur `/auth/password/forgot` et `/auth/password/reset`
4. Ajouter un logging d'IP (anonymisé) dans les routes de formulaire public
5. Considérer un rate limiting serveur plus strict que 5/heure pour les formulaires de contact