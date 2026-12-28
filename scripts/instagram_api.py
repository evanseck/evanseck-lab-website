"""
Shared by update_instagram.py and post_instagram.py: talking to Instagram.

Meta has two kinds of connection, and either works here:
  * newer apps ("Unified login"): graph.facebook.com. Needs both secrets, INSTAGRAM_TOKEN and
    INSTAGRAM_ACCOUNT_ID (the number Meta shows next to the account);
  * older apps ("Instagram login"): graph.instagram.com. Needs INSTAGRAM_TOKEN only.
Never print the token: the logs of a public repository are public.
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request


class Problem(Exception):
    pass


class Instagram:
    def __init__(self):
        self.token = os.environ.get("INSTAGRAM_TOKEN", "").strip()
        account = os.environ.get("INSTAGRAM_ACCOUNT_ID", "").strip()
        if not self.token:
            raise Problem("there is no INSTAGRAM_TOKEN secret yet (Settings, Secrets and variables, Actions)")
        old = os.environ.get("INSTAGRAM_API", "https://graph.instagram.com")
        new = os.environ.get("FACEBOOK_API", "https://graph.facebook.com")
        problems = []
        self.renewable = False                    # only the older kind of token is renewed by the daily run
        if account:
            self.host = new
            try:
                me = self.call(account, fields="username")
                self.id, self.username = account, me.get("username", "")
                return
            except Problem as e:
                problems.append(str(e))
        self.host = old
        try:
            me = self.call("me", fields="user_id,username")
            self.id, self.username, self.renewable = me.get("user_id") or me["id"], me.get("username", ""), True
        except Problem as e:
            problems.append(str(e))
            if not account:
                problems.append("If the token comes from Meta's 'Unified login' page, the INSTAGRAM_ACCOUNT_ID secret is needed too.")
            raise Problem(" / ".join(problems)) from None

    def call(self, path, post=False, **params):
        data = urllib.parse.urlencode({**params, "access_token": self.token})
        req = urllib.request.Request(f"{self.host}/{path}" + ("" if post else f"?{data}"),
                                     data=data.encode() if post else None,
                                     headers={"User-Agent": "evanseck-group-website"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            try:
                message = json.load(e)["error"]["message"]
            except Exception:
                message = f"HTTP {e.code}"
            raise Problem("Instagram said: " + message.replace(self.token, "***")) from None
        except urllib.error.URLError as e:
            raise Problem(f"Instagram could not be reached ({e.reason})") from None
