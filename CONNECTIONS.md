# RouteForge connections

Sign in and open **Connections** in the sidebar. Each user authorizes their own accounts. A Google login alone does not connect Gmail. Save drafts before OAuth redirects.

## Configure the provider

Register this exact callback with each web OAuth application.

```
https://routeforge-pied.vercel.app/api/oauth-callback
```

Store credentials only on the Render backend.

- [Google Cloud](https://console.cloud.google.com/auth/clients) uses GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET. Enable the Gmail API. Include gmail.readonly and gmail.send in [Data Access](https://console.cloud.google.com/auth/scopes) and approve both when reconnecting. Add the correct accounts as test users while in testing. Review [verification requirements](https://developers.google.com/workspace/gmail/api/auth/scopes) before wider release. Calendar uses its own calendar.events.readonly grant.
- [GitHub OAuth Apps](https://github.com/settings/developers) uses GITHUB_CLIENT_ID and GITHUB_CLIENT_SECRET. The [repo scope](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/scopes-for-oauth-apps) grants broad repository access. Only grant it if you trust the deployment. Public analysis works without a connected account. Organization restrictions, SSO and branch protection still apply.
- [LinkedIn developer apps](https://www.linkedin.com/developers/apps) uses LINKEDIN_CLIENT_ID and LINKEDIN_CLIENT_SECRET. Enable Sign In with LinkedIn using OpenID Connect. Default scopes are openid and profile. Only after LinkedIn grants the relevant product, add permitted space-separated scopes to LINKEDIN_APPROVED_SCOPES and redeploy. Reconnect to apply new grants. Company searches use rw_organization_admin with the [organization API](https://learn.microsoft.com/en-us/linkedin/marketing/community-management/organizations/organization-lookup-api) and LINKEDIN_VERSION (default 202606). This scope grants administrative rights. Person lookup requires r_basicprofile **and** partner entitlement to [other member profiles](https://learn.microsoft.com/en-us/linkedin/shared/integrations/people/profile-api), using an app-specific ID. Public personal URLs do not grant access. Results are view-only. For extraction from independently obtained material, select Profile text and paste only information you may share.

## Workflows

- **Gmail** opens eight messages per page. Use Gmail search operators, open a message to read inline text (up to 60,000 characters), then choose Attach to Agent or Write to sender. Attachments are skipped. Compose sends a fresh plain-text message to one recipient. Review the sending account, address and content before confirming. If the network fails, check Sent before retrying.
- **GitHub** accepts owner/repository or a repository URL. Explain repository uses the default branch and prepares a prompt. Choose a branch and browse directories for a specific file. Select Load file before editing an existing file. For a new file, provide a path and content. Review diff and confirm to create a single commit directly on the selected branch. The GitHub button on generated code also opens the editor. Files must be UTF-8 text, up to 40 KB. No workflow edits, force pushes or shell commands. If a file changes after loading, reload before editing. The recent repository and branch suggestions are bounded. You can type names directly.
- **Agent** receives only selected sources. A selected repository allows the model to inspect files, the tree and open issues. Attached text is capped at 12,000 characters. Submitting shares prompts and selected content with OpenRouter or Groq and replies can include it in chat history. Avoid secrets and sensitive data. Clear attachments between tasks.

The single Render worker holds access tokens in memory for up to one hour. Sign out, disconnect or a worker restart clears local grants. Revoke outstanding access in provider settings. Write reviews expire after five minutes and are bound to one session and grant. Only the confirmed snapshot is sent. No refresh token is stored. A GitHub commit may trigger repository automation.

## Model routing on Render

Auto chooses Qwen 3.8 27B on Groq for simple requests, Nemotron 3 Ultra on OpenRouter for complex tasks and Flint 1.1 on OpenRouter for coding and repository requests. If unavailable, Auto can use GPT-OSS 120B on Groq or Nemotron Lightning on OpenRouter. Manual model choices never cross providers. Each answer shows the final responding model. Set OPENROUTER_API_KEY and GROQ_API_KEY on Render.

Choose Image or PDF to render up to four pages locally and send them with your prompt to Nemotron 3.5 Super VL on OpenRouter. The extracted answer is stored in a new conversation. Check important values against the original. Uploaded pages are excluded from stored history.

Create image uses Cloudflare Workers AI FLUX.1 Schnell. Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN with Workers AI access on Render. Use a free-plan account to avoid paid overage. Generated images are returned for download without being stored in chat. Provider rate limits apply.
