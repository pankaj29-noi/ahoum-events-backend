# Email verification contract

The assignment gives `POST /auth/verify-email` a JSON body containing `email` and `otp`. It does not describe an accompanying cookie. Version `7d1718f` kept the JSON body but required the initiating client's cookie, so a fresh client with only those two fields received a 400. The submitted API preserves the same JSON body and documents two ways to prove the pending signup.

| Client | Workflow |
| --- | --- |
| Swagger in a browser | Use **Try it out** for signup and verification on the same Swagger host. The browser receives and sends the HttpOnly cookie automatically. |
| Postman | On a full collection run, its signup scripts save the `X-Signup-Receipt` response header in run-local state and attach it to verification. When sending requests individually, the cookie jar handles the same flow. |
| Independent HTTP client | Preserve the signup cookie, or store the signed `X-Signup-Receipt` response header privately and send it in the verification request. Resend accepts the same alternatives. |

Missing or invalid proof returns `registration_session_required`. It does not consume an OTP attempt. If both proofs are present, the explicit header takes precedence. Verification consumes the OTP and clears the browser cookie. If the signup cookie and receipt are both lost, restart signup after the current five-minute code expires.

## Threat model and tradeoff

An actor who can submit a pending signup could choose credentials for an address they do not own. An address owner who verifies that separate pending signup with only the emailed OTP would activate those credentials. Requiring the signed proof connects activation to the credential-setting signup. The receipt has the same purpose as the browser cookie and allows the proof to be carried across cookie-free clients. It is bound to the pending credentials, and restarting signup replaces those credentials and invalidates the previous proof.

The extra proof remains a deliberate compatibility extension beyond the PDF's two-field example. A client that drops the signup response headers and cookies cannot verify with the OTP alone. The receipt is private, should be sent over HTTPS, and should stay out of logs and exports. Signup responses use `Cache-Control: no-store`. The OTP retains its five-minute expiry and attempt limit. This design does not protect against compromise of both the registration proof and the mailbox.

[Account pre-hijacking research](https://www.microsoft.com/en-us/msrc/blog/2022/05/pre-hijacking-attacks)
