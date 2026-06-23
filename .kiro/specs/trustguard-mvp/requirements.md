# Requirements Document

## Introduction

TrustGuard MVP is a deliberately scoped-down version of the larger TrustGuard AI / Zero Trust Identity Fabric. The MVP exists to answer exactly one question on every login and session: **"Is the currently logged-in user still the legitimate user?"** Every feature in this document serves that question.

The system authenticates users with email and password, collects behavioral signals at each login (login hour, IP-derived country, device, session duration), runs those signals through an AI anomaly detector (scikit-learn Isolation Forest), computes a Trust Score from a fixed penalty model, and applies an adaptive response (allow, require MFA, or terminate). Users see their own Trust Score and session risk on a dashboard; administrators monitor users, sessions, and alerts through an admin portal. All security-relevant actions are written to an immutable audit log.

The architecture is: React frontend → FastAPI API layer → Risk Engine → PostgreSQL, with an AI model (Isolation Forest) feeding the Risk Engine and a Response Engine acting on the resulting score. Where reasonable, the MVP reuses and trims existing backend pieces (FastAPI auth routes, ORM models, the Isolation Forest anomaly service, and the risk engine) rather than rebuilding from scratch, but the requirements below describe MVP behavior independent of implementation.

### Explicitly Out of Scope (deferred / Series-A)

The following are intentionally excluded from this MVP: full IAM, full PAM, full SIEM, full EDR, quantum security, SAML/OIDC/SCIM federation, 50+ integrations, multi-provider billing, white-label branding, an OAuth2/OIDC provider, WebAuthn/FIDO2, GDPR data-nuke, and superadmin/impersonation. Google social login is an optional nice-to-have, not a committed MVP requirement.

## Glossary

- **TrustGuard**: The overall MVP system comprising the frontend, API layer, Risk Engine, AI model, Response Engine, and database.
- **Auth_Service**: The component that handles registration, email + password authentication, and JWT session issuance.
- **Behavioral_Collector**: The component that captures contextual signals for each login and session (login hour, IP-derived country, device, session duration).
- **Anomaly_Engine**: The scikit-learn Isolation Forest model that consumes behavioral features and outputs an anomaly score between 0 and 1.
- **Risk_Engine**: The component that computes the Trust Score by subtracting fixed penalties from a starting value of 100.
- **Response_Engine**: The component that maps a Trust Score to an adaptive response (Allow, Require MFA, or Terminate).
- **Trust_Score**: An integer from 0 to 100 representing confidence that the logged-in user is legitimate. Higher is more trusted.
- **Risk_Level**: A categorical label derived from the Trust Score and shown to users: Low, Medium, or High.
- **Anomaly_Score**: A floating-point value from 0 to 1 produced by the Anomaly_Engine; higher means more anomalous.
- **MFA_Service**: The component that issues and verifies a multi-factor challenge when step-up authentication is required.
- **Admin_Portal**: The administrator-facing area providing Dashboard, Users, Sessions, and Alerts pages.
- **User_Dashboard**: The end-user-facing page showing the current Trust Score, session risk level, last login time, and device.
- **Alert**: A record generated for a suspicious login, a new device, or a new country.
- **Audit_Log**: An immutable record of a security-relevant event containing user identity, event type, risk score, and timestamp.
- **New_Device**: A device (browser + operating system combination) not previously observed for the user.
- **New_Country**: An IP-derived country not previously observed for the user.
- **Unusual_Time**: A login hour the Anomaly_Engine treats as outside the user's normal pattern.
- **Session**: A live authenticated session represented by a JWT and tracked with its IP, device, country, and Trust Score.
- **Administrator**: A user with the admin role who can access the Admin_Portal.
- **End_User**: A user with the standard user role who can access only the User_Dashboard and their own data.

## Requirements

### Requirement 1: User Registration

**User Story:** As a new user, I want to register with my email and password, so that I can create an account and access TrustGuard.

#### Acceptance Criteria

1. WHEN a registration request is submitted with an email and a password, THE Auth_Service SHALL create a user record storing the email and a bcrypt hash of the password.
2. IF a registration request uses an email that already exists, THEN THE Auth_Service SHALL reject the request with a 409 conflict response and SHALL NOT create a duplicate user record.
3. THE Auth_Service SHALL store the user creation timestamp in the user record at registration time.
4. IF a registration request omits the email or the password, THEN THE Auth_Service SHALL reject the request with a 400 validation error.
5. THE Auth_Service SHALL store the password only as a bcrypt hash and SHALL NOT store the plaintext password.

### Requirement 2: Email and Password Login with JWT Sessions

**User Story:** As a registered user, I want to log in with my email and password, so that I receive an authenticated session and a trust assessment.

#### Acceptance Criteria

1. WHEN a login request is submitted with credentials that match a stored email and bcrypt password hash, THE Auth_Service SHALL issue a signed JWT representing the session.
2. IF a login request is submitted with an email that does not exist or a password that does not match the stored hash, THEN THE Auth_Service SHALL reject the request with a 401 unauthorized response.
3. WHEN the Auth_Service issues a JWT, THE Auth_Service SHALL include an expiration claim and SHALL reject expired tokens on subsequent requests.
4. IF a request is made to a protected endpoint with a missing, malformed, or expired JWT, THEN THE Auth_Service SHALL reject the request with a 401 unauthorized response.
5. WHEN a login succeeds, THE Auth_Service SHALL record the login timestamp as the user's last login time.
6. WHEN a login succeeds, THE TrustGuard SHALL create a Session record containing the user identifier, IP address, device, IP-derived country, and computed Trust Score.

### Requirement 3: Behavioral Signal Collection

**User Story:** As a security operator, I want each login and session to capture behavioral context, so that the AI and Risk Engine have signals to assess legitimacy.

#### Acceptance Criteria

1. WHEN a login is processed, THE Behavioral_Collector SHALL capture the login hour in 24-hour UTC form as an integer from 0 to 23.
2. WHEN a login is processed, THE Behavioral_Collector SHALL derive the country from the request IP address and record it on the Session.
3. WHEN a login is processed, THE Behavioral_Collector SHALL capture the device as the combination of browser and operating system parsed from the request.
4. WHILE a session is active, THE Behavioral_Collector SHALL track the session duration measured from session creation.
5. IF the request IP address cannot be resolved to a country, THEN THE Behavioral_Collector SHALL record the country as "Unknown" and continue processing the login.

### Requirement 4: AI Anomaly Detection

**User Story:** As a security operator, I want an AI model to score how anomalous a login is, so that unusual behavior contributes to the trust decision.

#### Acceptance Criteria

1. WHEN behavioral signals are collected for a login, THE Anomaly_Engine SHALL produce an Anomaly_Score between 0 and 1 inclusive, where a higher value indicates a more anomalous login.
2. THE Anomaly_Engine SHALL compute the Anomaly_Score using login hour, device, country, and session duration as input features.
3. THE Anomaly_Engine SHALL use a scikit-learn Isolation Forest model to evaluate the input features.
4. WHEN the Anomaly_Engine classifies a login as anomalous, THE Risk_Engine SHALL treat the login as having an anomaly detected for penalty purposes.
5. IF the Anomaly_Engine cannot evaluate a login because a feature is missing, THEN THE Anomaly_Engine SHALL treat the missing feature with a neutral default value and still return an Anomaly_Score.

### Requirement 5: Trust Score Calculation

**User Story:** As a security operator, I want a deterministic Trust Score computed from defined penalties, so that trust decisions are explainable and consistent.

#### Acceptance Criteria

1. THE Risk_Engine SHALL begin every Trust Score calculation at a base value of 100.
2. WHERE the login is from a New_Device, THE Risk_Engine SHALL subtract 25 from the Trust Score.
3. WHERE the login is from a New_Country, THE Risk_Engine SHALL subtract 35 from the Trust Score.
4. WHERE the Anomaly_Engine detects an anomaly, THE Risk_Engine SHALL subtract 20 from the Trust Score.
5. WHERE the login occurs at an Unusual_Time, THE Risk_Engine SHALL subtract 10 from the Trust Score.
6. THE Risk_Engine SHALL compute the final Trust Score as 100 minus the sum of all applicable penalties, clamped to the range 0 to 100 inclusive.
7. WHEN multiple penalty conditions apply to a single login, THE Risk_Engine SHALL subtract every applicable penalty.

### Requirement 6: Adaptive Response

**User Story:** As a security operator, I want the system to act on the Trust Score automatically, so that risky sessions are challenged or terminated without manual intervention.

#### Acceptance Criteria

1. IF the final Trust Score is greater than 75, THEN THE Response_Engine SHALL allow the session and grant access.
2. IF the final Trust Score is greater than or equal to 50 and less than or equal to 75, THEN THE Response_Engine SHALL require multi-factor authentication before granting access.
3. IF the final Trust Score is less than 50, THEN THE Response_Engine SHALL terminate the session and deny access.
4. WHEN the Response_Engine requires multi-factor authentication, THE TrustGuard SHALL record an MFA_TRIGGERED event in the Audit_Log.
5. WHEN the Response_Engine terminates a session, THE TrustGuard SHALL record a SESSION_BLOCKED event in the Audit_Log.
6. THE Response_Engine SHALL derive the displayed Risk_Level from the Trust Score as Low for scores greater than 75, Medium for scores from 50 to 75 inclusive, and High for scores below 50.

### Requirement 7: MFA Verification

**User Story:** As a user with a medium-risk session, I want to complete a multi-factor challenge, so that I can prove my identity and continue.

#### Acceptance Criteria

1. WHEN multi-factor authentication is required for a session, THE MFA_Service SHALL present a verification challenge to the user before granting access.
2. WHEN a user submits a valid MFA verification, THE MFA_Service SHALL grant access for the session and record the successful verification.
3. IF a user submits an invalid MFA verification, THEN THE MFA_Service SHALL deny access for the session and SHALL NOT grant access.
4. WHILE multi-factor authentication is required and not yet completed, THE TrustGuard SHALL withhold access to protected user data.

### Requirement 8: User Dashboard

**User Story:** As an end user, I want a dashboard showing my trust and session details, so that I understand my current security standing.

#### Acceptance Criteria

1. WHEN an authenticated End_User opens the User_Dashboard, THE User_Dashboard SHALL display the current Trust_Score as a value out of 100.
2. WHEN an authenticated End_User opens the User_Dashboard, THE User_Dashboard SHALL display the session Risk_Level as Low, Medium, or High.
3. WHEN an authenticated End_User opens the User_Dashboard, THE User_Dashboard SHALL display the last login time.
4. WHEN an authenticated End_User opens the User_Dashboard, THE User_Dashboard SHALL display the device as the browser and operating system of the current session.
5. WHILE no Trust_Score has yet been computed for a user, THE User_Dashboard SHALL display the Trust_Score as the base value of 100.

### Requirement 9: Admin Portal

**User Story:** As an administrator, I want a portal to monitor users, sessions, and alerts, so that I can oversee the security of all accounts.

#### Acceptance Criteria

1. WHERE the authenticated user has the admin role, THE Admin_Portal SHALL provide Dashboard, Users, Sessions, and Alerts pages.
2. IF a user without the admin role requests an Admin_Portal page, THEN THE TrustGuard SHALL deny access with a 403 forbidden response.
3. WHEN an Administrator opens the Users page, THE Admin_Portal SHALL display each user with the user's current Trust_Score and risk history.
4. WHEN an Administrator opens the Sessions page, THE Admin_Portal SHALL display active sessions with their user, device, country, and Trust_Score.
5. WHEN an Administrator opens the Alerts page, THE Admin_Portal SHALL display Alerts for suspicious logins, new devices, and new countries.
6. WHEN an Administrator selects a user from the Users page, THE Admin_Portal SHALL display a user detail view containing that user's Trust_Score and risk history.

### Requirement 10: Alerts

**User Story:** As an administrator, I want alerts raised for risky events, so that I can investigate potential account compromise.

#### Acceptance Criteria

1. WHEN a login is classified as anomalous by the Anomaly_Engine, THE TrustGuard SHALL create an Alert of type suspicious login associated with the user.
2. WHEN a login is detected from a New_Device, THE TrustGuard SHALL create an Alert of type new device associated with the user.
3. WHEN a login is detected from a New_Country, THE TrustGuard SHALL create an Alert of type new country associated with the user.
4. WHEN an Alert is created, THE TrustGuard SHALL record the associated user, the alert type, a severity, and the creation timestamp.

### Requirement 11: Audit Logging

**User Story:** As a security operator, I want an immutable audit trail, so that security events can be reviewed and investigated.

#### Acceptance Criteria

1. WHEN a security-relevant event occurs, THE Audit_Log SHALL store the user identifier, the event type, the associated risk score, and the timestamp.
2. THE Audit_Log SHALL support the event types LOGIN, LOGOUT, MFA_TRIGGERED, and SESSION_BLOCKED.
3. WHEN a login succeeds, THE TrustGuard SHALL write a LOGIN event to the Audit_Log.
4. WHEN a user logs out, THE TrustGuard SHALL write a LOGOUT event to the Audit_Log.
5. THE Audit_Log SHALL retain written records without providing an update or delete operation through the API.

### Requirement 12: Multi-User Support and Data Isolation

**User Story:** As an end user, I want my data kept separate from other users, so that I can only see my own trust and session information.

#### Acceptance Criteria

1. THE TrustGuard SHALL support multiple concurrently registered users, each with an independent Trust_Score, session history, and risk history.
2. WHEN an End_User requests trust, session, or audit data, THE TrustGuard SHALL return only records belonging to that authenticated user.
3. IF an End_User requests data belonging to another user, THEN THE TrustGuard SHALL deny the request with a 403 forbidden response.
4. WHERE the authenticated user has the admin role, THE TrustGuard SHALL allow access to records across all users.

### Requirement 13: API Endpoints

**User Story:** As a frontend developer, I want a defined set of API endpoints, so that the React application can drive every MVP feature.

#### Acceptance Criteria

1. THE API_Layer SHALL expose POST /auth/login for email and password authentication returning a JWT and trust assessment.
2. THE API_Layer SHALL expose POST /auth/register for new user registration.
3. WHERE the request carries a valid JWT, THE API_Layer SHALL expose GET /user/profile returning the authenticated user's profile.
4. WHERE the request carries a valid JWT, THE API_Layer SHALL expose GET /trust-score returning the authenticated user's current Trust_Score and Risk_Level.
5. WHERE the request carries a valid JWT, THE API_Layer SHALL expose GET /sessions returning the authenticated user's sessions, and SHALL return all sessions WHERE the user has the admin role.
6. WHERE the request carries a valid JWT, THE API_Layer SHALL expose GET /alerts returning Alerts visible to the authenticated user.
7. WHERE the request carries a valid JWT, THE API_Layer SHALL expose POST /mfa/verify to verify a multi-factor challenge.
8. WHERE the request carries a valid JWT, THE API_Layer SHALL expose GET /audit-logs returning Audit_Log records visible to the authenticated user.
9. IF a request to any JWT-protected endpoint lacks a valid JWT, THEN THE API_Layer SHALL respond with a 401 unauthorized response.

### Requirement 14: Data Model Persistence

**User Story:** As a backend developer, I want defined persistent tables, so that users, sessions, risk events, and audit logs are stored reliably in PostgreSQL.

#### Acceptance Criteria

1. THE TrustGuard SHALL persist users with the fields id, name, email, password_hash, and created_at.
2. THE TrustGuard SHALL persist sessions with the fields id, user_id, ip, device, country, trust_score, and created_at.
3. THE TrustGuard SHALL persist risk_events with the fields id, user_id, risk_type, severity, and timestamp.
4. THE TrustGuard SHALL persist audit_logs with the fields id, user_id, action, and timestamp.
5. THE TrustGuard SHALL store all persistent records in a PostgreSQL database.

### Requirement 15: Containerized Deployment

**User Story:** As an operator, I want the MVP to run via Docker Compose, so that I can deploy the full stack consistently.

#### Acceptance Criteria

1. THE TrustGuard SHALL provide a Docker Compose configuration that starts the React frontend, the FastAPI backend, and the PostgreSQL database.
2. WHEN the Docker Compose configuration is started, THE TrustGuard SHALL route frontend and API traffic through an Nginx reverse proxy.
3. WHEN the backend container starts, THE TrustGuard SHALL connect to the PostgreSQL database before serving authenticated requests.
4. IF the PostgreSQL database is unavailable at backend startup, THEN THE TrustGuard SHALL fail startup with a logged error rather than serving requests without persistence.
