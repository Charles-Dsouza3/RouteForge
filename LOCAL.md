# This computer

Open Connections → This computer in the signed-in RouteForge web app. The browser and companion must run on the same device. No account or API key is needed for the companion itself.

## Read project files

Choose Files → Choose folder to browse a directory, or Open files to select several files from Explorer. Direct folder browsing works in desktop Chrome and Edge. The fallback uses the browser's folder picker. Browser access is read-only. Some directories and credential filenames are excluded. Select a smaller subfolder if a directory has over 5,000 entries.

Preview plain text or code files up to 2 MB. Agent accepts up to 12,000 characters per attachment. Multi-file selections allow up to 12 small files that fit together. Review for secrets, then choose Attach to Agent. Sending a prompt shares the attachment with the model provider. A response may quote it in saved history. Clear the attachment before unrelated questions.

## Run a command

1. Download [the Python companion](https://routeforge-pied.vercel.app/routeforge_local.py) and inspect the source. It uses the standard library on Python 3.11 or later.
2. Open a normal, non-administrator PowerShell window in a trusted project directory. Run the following if the download is in your Downloads folder.

~~~powershell
py "$HOME\Downloads\routeforge_local.py"
~~~

On macOS or Linux use a non-root terminal and run `python3 ~/Downloads/routeforge_local.py`.

3. In This computer → Terminal, paste the one-use pairing key within 15 minutes. Never paste it into chat. Allow local network access for RouteForge if prompted. A pairing is held in tab memory for up to an hour. Restart the companion after a page reload.
4. Choose PowerShell or Command Prompt on Windows, or sh on Unix. Try `Get-Location` in PowerShell or `dir` in Command Prompt. Click Review in local terminal. Read the exact command in the terminal window. Type the challenge there to approve once or press Enter to decline. Never approve unfamiliar instructions from a model, webpage or file.
5. Review the local result. Type `yes` to share the preview with the browser. Output is capped at 48 KB. Attaching to Agent is a separate step. Disconnect or press Ctrl+C in the companion terminal to stop.

The chat shortcuts `/files`, `/terminal`, `/powershell Get-Location`, `/cmd dir` and `/sh pwd` open the corresponding local controls. Shell code blocks also offer Review in terminal.

## Scope and limitations

The helper listens only on 127.0.0.1 port 47183. It accepts the production RouteForge origin with a pairing secret. Do not expose the port or run it on a remote host. A browser or organization policy may block loopback access.

Each approved command launches a fresh noninteractive shell in the companion's starting directory. It cannot attach to a running terminal session. The chosen browser folder is independent. The shell is **not sandboxed**. It runs with your OS permissions and can read credentials, write outside the project, delete files or access the network. Output approval controls only the preview returned by the helper. It cannot undo a command or prevent its network activity. Closing a browser tab doesn't stop a process. There is a 60-second limit with best-effort process termination. Avoid background jobs. For multiline commands or double quotes on Windows use PowerShell.

