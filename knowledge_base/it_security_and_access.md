# GoAified IT Security and Access Policy

## Identity, SSO, and Multi-Factor Authentication (MFA)
- All employees must authenticate through **company SSO** with **phishing-resistant MFA** (YubiKey hardware key or authenticator app). SMS OTP is **not** permitted for production systems.
- Minimum password length is **14 characters** (passphrase recommended). Password reuse across personal and work accounts is strictly prohibited.
- Passwords must be stored in the company-provisioned password manager (1Password). Do **not** store API keys, tokens, or passwords in Slack, Notion, Confluence, email, or Git repositories.

## VPN and Network Security
- Accessing internal databases, staging/production dashboards, or client VPCs requires connecting via the **GoAified WireGuard VPN** first.
- Public Wi-Fi networks (cafes, airports, hotels) must **always** be used with VPN enabled.
- Split tunneling for internal CIDR ranges is disabled by IT policy.

## Data Classification and AI Tool Usage
- **Public:** Marketing site, open-source documentation.
- **Internal:** HR/IT policies, sprint boards, non-sensitive architecture notes.
- **Confidential:** Client source code, commercial proposals, API keys, credentials.
- **Restricted (PII):** Employee personal email, phone number, home address, Aadhaar/PAN/SSN, bank account details, salary records, and health documents.
- **Rule:** Restricted PII must **never** be pasted into unapproved consumer AI tools, public chatbots, or external pastebins. Internal AI agents must redact Restricted PII before responding to users.

## Phishing, USB, and Device Hygiene
- Report suspected phishing emails immediately by clicking "Report Phish" or filing a **P1 IT Security ticket**. Do not click links or forward attachments to coworkers.
- Unencrypted personal USB drives and removable storage media are blocked on company laptops.
- Laptop screens must auto-lock after **5 minutes** of inactivity; full-disk encryption (FileVault / BitLocker) is mandatory and verified by MDM.
