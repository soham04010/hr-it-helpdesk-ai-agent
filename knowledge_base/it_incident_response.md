# GoAified IT Incident Response and Support SLA Policy

## Ticket Severity Levels and SLAs
| Severity | Definition | First Response SLA | Resolution Target |
| :--- | :--- | :--- | :--- |
| **P1 (Critical)** | Security breach, lost/stolen laptop, production outage, suspected phishing click | **15 minutes** | **4 hours** |
| **P2 (High)** | VPN down blocking multiple staff, broken primary laptop, MFA lockout | **1 hour** | **8 business hours** |
| **P3 (Normal)** | Software/repo access request, monitor issue, staging tool permissions | **4 business hours** | **2 business days** |
| **P4 (Low)** | General IT questions, keyboard/mouse replacement, ergonomic accessories | **1 business day** | **5 business days** |

## Lost, Stolen, or Compromised Laptop Protocol
If a company laptop or phone is lost or stolen:
1. Notify **IT Security (E104)** immediately via phone or file a **P1 IT ticket**.
2. IT Operations will trigger a **remote wipe and MDM lock** within 15 minutes and revoke SSO sessions, GitHub tokens, and VPN certificates.
3. File a police report within **24 hours** and share the FIR copy with People Ops and IT Operations for insurance claims.
4. A loaner laptop is provided within **1 business day** in Bengaluru or Delhi.

## Password Resets and MFA Lockouts
- Self-service SSO password resets work through the recovery authenticator.
- If you are completely locked out of MFA (lost phone or YubiKey), open a **P2 IT ticket** (or call IT Security from a verified secondary number). Identity verification via live video check with your manager or IT Lead is required before MFA reset.

## Escalation Matrix
- **Level 1:** Helpdesk AI Agent / IT Ticket Queue
- **Level 2:** IT Security Lead (Ananya Iyer, E104)
- **Level 3:** VP of Engineering (Aarav Mehta, E101)
- **After-hours P1:** Use the PagerDuty escalation channel; do not wait for morning business hours.
