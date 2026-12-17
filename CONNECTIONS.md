# Connecting apps to RouteForge

Sign in and open Connections in the sidebar or use Agent → Connect tools. Public GitHub, saved notes and text uploads work immediately. Connect a public repository by entering owner/repo. To use an export instead, attach a small plain text, CSV or plain email file up to 12 KB. Remove secrets and unnecessary personal information first.

## One-time deployment setup

Register your own OAuth apps. Do not paste secrets into chat, Vercel frontend variables or the repository. Set the following exact callback on each web application.

```
https://routeforge-pied.vercel.app/api/oauth-callback
```

1. In [Google Cloud](https://console.cloud.google.com/auth/clients), create or select a project, enable Gmail API and Calendar API, configure the OAuth consent screen and add test users during testing. Create a Web application client with the redirect URI above. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in the backend's Render Environment. Request only [Gmail read access](https://developers.google.com/workspace/gmail/api/auth/scopes) and [Calendar event read access](https://developers.google.com/workspace/calendar/api/auth) for the service selected. Gmail read access is restricted. Keep this in testing until Google's applicable verification, data-use and security requirements have been addressed.
2. In [LinkedIn Developer Apps](https://www.linkedin.com/developers/apps), create an app and enable [Sign In with LinkedIn using OpenID Connect](https://learn.microsoft.com/en-us/linkedin/consumer/integrations/self-serve/sign-in-with-linkedin-v2). Add the callback under Auth. Configure LINKEDIN_CLIENT_ID and LINKEDIN_CLIENT_SECRET on Render. Only openid and profile are requested. This does not grant access to messaging, contacts or posting.
3. Save and deploy on Render. The Setup buttons become Connect when both variables for that provider exist. Each RouteForge user must authorize separately. Connecting redirects the current tab, so save drafts first.

## Data handling

The single-worker backend retains access tokens in memory for at most one hour and requests no refresh tokens. Disconnect, sign out or restarting the worker removes local access. Use the provider's account settings to revoke grants. OAuth tokens are never included in prompts. Browsing returns recent Gmail headers and previews, upcoming primary calendar events, or basic LinkedIn profile fields. Selecting one item attaches it to the composer. Review before sending. Attached content is processed by OpenRouter and replies may include it in saved chat history. Remove the attachment to stop including it on subsequent turns. Delete chats and notes separately.

For another domain, update the callback constant and allowed origin in the backend and register the new redirect. Use HTTPS, keep the same-origin proxy, and configure access logging to exclude OAuth query parameters.
