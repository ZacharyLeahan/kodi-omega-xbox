# Native ngrok transport for Xbox MCP

The Xbox opens an SSH connection to ngrok and serves MCP at the HTTPS domain assigned to the account. Kodi must be running.

## Build

Check out the pinned NXDK fork for its libssh2 and Mbed TLS source trees, Xbox configuration and Makefile. Pass that checkout as `--xssh`. [Pinned XSSH source](https://github.com/ZacharyLeahan/xbox-ssh-client-nxdk/tree/e0717c3197c38abae6c6adead82b6d2d3e94569f) · [Original client by jws325](https://github.com/jws325/Xbox-ssh-client) Run the following with the XODK clang and LLVM tools on PATH.

A fresh checkout at this revision has a libssh2 gitlink without a submodule mapping and needs a separate Mbed TLS tree. An existing empty gitlink directory can stop the pinned [dependency helper](https://github.com/ZacharyLeahan/xbox-ssh-client-nxdk/blob/e0717c3197c38abae6c6adead82b6d2d3e94569f/tools/fetch-deps.sh). Use a **new** path outside Omega, no spaces, and Git with LF checkout. In MSYS2 Bash set `XSSH` to that absolute path, `PYTHON` to Windows Python, and set the SDK variables from the [application guide](../../README.md#xodk-application). Run from the Omega root.

```bash
set -eu
: "${XSSH:?choose a new absolute path}" "${PYTHON:?set the Python command}"
test ! -e "$XSSH"
git -c core.autocrlf=false clone --no-checkout https://github.com/ZacharyLeahan/xbox-ssh-client-nxdk.git "$XSSH"
git -C "$XSSH" -c core.autocrlf=false checkout --detach e0717c3197c38abae6c6adead82b6d2d3e94569f
git -c core.autocrlf=false clone --depth 1 --branch libssh2-1.11.1 https://github.com/libssh2/libssh2.git "$XSSH/third_party/libssh2"
git -c core.autocrlf=false clone --depth 1 --branch v3.6.5 https://github.com/Mbed-TLS/mbedtls.git "$XSSH/third_party/mbedtls"
test "$(git -C "$XSSH/third_party/libssh2" rev-parse HEAD)" = a312b43325e3383c865a87bb1d26cb52e3292641
test "$(git -C "$XSSH/third_party/mbedtls" rev-parse HEAD)" = e185d7fd85499c8ce5ca2a54f5cf8fe7dbe3f8df
(cd "$XSSH" && "$PYTHON" -B tools/patch-libssh2-nxdk.py)
"$PYTHON" -B xbox/tools/xssh-xodk/build.py --xssh "$XSSH" --sdk "$XODK_SDK" --source "$XODK_SOURCE" --output xbox/build/xssh
```

This builds local link inputs. No account, public tunnel, pairing or deployment is needed to compile. Keep the source and prepared library separate from portable user settings.

Configure the Kodi application with `-DKODI_XBOX_XSSH_PREFIX=PATH_TO_LIBRARY`. Install the matching settings XML, Estuary skin and English language strings with the XBE. The installation directory must be writable so Kodi can save its private key.

## Pair a phone

Use this when an agent needs to reach Kodi from outside your home. For a client on the same network, use the LAN MCP address in Connections → Personal agents.

1. Open **Settings → Connections → Public access → Show setup code for ngrok**. If prompted, enable the Kodi web server for your home network. Note the TV code, close the dialog and scan the QR code on a phone connected to your trusted home Wi-Fi. You can also type the displayed URL.
2. Enter the code on the phone. Kodi prepares an SSH identity on the Xbox. Copy its public key, open **ngrok SSH keys**, sign in or create an account, and choose **Add SSH Key**. The page also offers a downloadable public key. Already registered this Xbox? Skip to the domain.
3. Copy the hostname assigned to your account from **ngrok Domains**. Paste it into the setup page and select **Enable remote MCP**. Kodi saves the domain, enables MCP and starts the tunnel.
4. Copy the MCP URL and bearer token into your agent’s Streamable HTTP connection. **Refresh status** shows the tunnel’s progress. Keep the token private. Switch off **Enable public access via ngrok** in Public access to disconnect.

Each TV code lasts ten minutes and allows five incorrect attempts. Choose **Pair a phone** again for a new code. The setup page uses local HTTP. The agent connects over public HTTPS. An existing console identity and bearer token carry forward when pairing another phone.

[ngrok SSH keys](https://dashboard.ngrok.com/ssh-keys) · [ngrok domains](https://dashboard.ngrok.com/domains)
