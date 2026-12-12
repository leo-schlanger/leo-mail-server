#!/usr/bin/env python3
"""Create spam classifier training samples (SpamTrainingSample) in Stalwart 1.2.

Runs on the mail host as root (admin password read from /root/mail-credentials.txt).
Dry-run by default: prints counts only, never subjects, senders or bodies.

  spam-treino.py --spam /root/spam-treino/Spam.mbox --ham-account c --ham-account d \
                 --ham-before 2026-12-15T00:00:00Z            # dry-run
  spam-treino.py ... --apply                                   # create samples

Spam: a dir of .eml files or an mbox (Google Takeout; if the mbox has
X-Gmail-Labels, only messages labelled Spam are used).
Ham: Inbox messages of the given accounts received before --ham-before (the moment
the owner finished moving spam out of that Inbox), without the $junk keyword.
Mail is never moved or changed; blobs are uploaded/copied to the admin account.
--apply saves the samples before/after and the new ids (for undo) in
/root/backups/spam-treino-<ts>/. Training itself is a separate CLI command (printed).
See docs/spam-treino.md.
"""
import argparse, base64, json, mailbox, os, sys, time, urllib.request
from email.parser import BytesHeaderParser

BASE = "http://127.0.0.1:8480"
ADMIN = "admin@leoschlanger.com"
USING = ["urn:ietf:params:jmap:core", "urn:ietf:params:jmap:mail", "urn:ietf:params:jmap:blob",
         "urn:stalwart:jmap"]
MAX_SIZE = 2 * 1024 * 1024
MIN_SAMPLES = 100


def auth_header():
    with open("/root/mail-credentials.txt") as f:
        pw = next(l.split()[1] for l in f if l.split() and l.split()[0] == ADMIN)
    return "Basic " + base64.b64encode(f"{ADMIN}:{pw}".encode()).decode()


AUTH = None


def http(path, data=None, ctype="application/json"):
    req = urllib.request.Request(BASE + path, data=data,
                                 headers={"Authorization": AUTH, "Content-Type": ctype})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def jmap(*calls, strict=True):
    body = {"using": USING, "methodCalls": [[m, a, str(i)] for i, (m, a) in enumerate(calls)]}
    out = http("/jmap", json.dumps(body).encode())["methodResponses"]
    for name, args, _ in out:
        if name == "error" or (strict and (args.get("notCreated") or args.get("notCopied"))):
            sys.exit(f"JMAP error: {name} {json.dumps(args)[:400]}")
    return [args for _, args, _ in out]


def load_spam(path):
    """Return raw messages (bytes) from a dir of .eml or an mbox file."""
    msgs = []
    if os.path.isdir(path):
        for n in sorted(os.listdir(path)):
            if n.lower().endswith(".eml"):
                with open(os.path.join(path, n), "rb") as f:
                    msgs.append(f.read())
    else:
        box = mailbox.mbox(path, create=False)
        for m in box:
            labels = m.get("X-Gmail-Labels")
            if labels is not None and "spam" not in labels.lower():
                continue
            msgs.append(m.as_bytes())
    ok = []
    for raw in msgs:
        h = BytesHeaderParser().parsebytes(raw)
        if len(raw) <= MAX_SIZE and h.get("From") and (h.get("Date") or h.get("Received")):
            ok.append(raw)
    return ok, len(msgs) - len(ok)


def ham_emails(acc, before, limit):
    """Ids and blobIds of the account's Inbox messages received before `before`."""
    r = jmap(["Mailbox/query", {"accountId": acc, "filter": {"role": "inbox"}}])
    inbox = r[0]["ids"][0]
    r = jmap(["Email/query", {"accountId": acc, "filter": {"inMailbox": inbox, "before": before},
                              "sort": [{"property": "receivedAt", "isAscending": False}],
                              "limit": limit}],
             ["Email/get", {"accountId": acc, "#ids": {"resultOf": "0", "name": "Email/query",
                                                         "path": "/ids"},
                            "properties": ["blobId", "keywords", "size"]}])
    return [e["blobId"] for e in r[1]["list"]
            if "$junk" not in e.get("keywords", {}) and e.get("size", 0) <= MAX_SIZE]


def samples(admin_acc):
    r = jmap(["x:SpamTrainingSample/query", {"accountId": admin_acc}],
             ["x:SpamTrainingSample/get", {"accountId": admin_acc,
                                           "#ids": {"resultOf": "0", "name": "x:SpamTrainingSample/query",
                                                    "path": "/ids"},
                                           "properties": ["id", "isSpam", "accountId"]}])
    return r[1]["list"]


def main():
    global AUTH
    ap = argparse.ArgumentParser()
    ap.add_argument("--spam", help="dir of .eml files or an mbox file")
    ap.add_argument("--ham-account", action="append", default=[], help="JMAP account id (c, d, ...)")
    ap.add_argument("--ham-before", help="UTC ISO time, e.g. 2026-12-15T00:00:00Z")
    ap.add_argument("--ham-limit", type=int, default=150, help="max ham per account")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    if a.ham_account and not a.ham_before:
        ap.error("--ham-account needs --ham-before")

    AUTH = auth_header()
    admin_acc = http("/jmap/session")["primaryAccounts"]["urn:ietf:params:jmap:mail"]
    before = samples(admin_acc)
    have_ham = sum(1 for s in before if not s["isSpam"])
    have_spam = len(before) - have_ham

    spam, skipped = load_spam(a.spam) if a.spam else ([], 0)
    ham = {acc: ham_emails(acc, a.ham_before, a.ham_limit) for acc in a.ham_account}
    n_ham = sum(len(v) for v in ham.values())

    print(f"samples now: ham={have_ham} spam={have_spam}")
    print(f"spam to add: {len(spam)} (skipped {skipped}: >2 MB or no From/Date)")
    for acc, v in ham.items():
        print(f"ham to add from account {acc}: {len(v)}")
    tot_ham, tot_spam = have_ham + n_ham, have_spam + len(spam)
    print(f"after: ham={tot_ham} spam={tot_spam} (need {MIN_SAMPLES} each: "
          f"{'ok' if min(tot_ham, tot_spam) >= MIN_SAMPLES else 'NOT ENOUGH'})")
    if not a.apply:
        print("dry-run: nothing created (use --apply)")
        return

    out = f"/root/backups/spam-treino-{time.strftime('%Y%m%d-%H%M%S')}"
    os.makedirs(out, mode=0o700)
    with open(f"{out}/samples-antes.json", "w") as f:
        json.dump(before, f)

    # Upload/copy every blob first, so a failure leaves no partial samples.
    todo = []
    for raw in spam:
        blob = http(f"/jmap/upload/{admin_acc}/", raw, "message/rfc822")["blobId"]
        todo.append({"blobId": blob, "isSpam": True})
    for acc, blobs in ham.items():
        for i in range(0, len(blobs), 50):
            r = jmap(["Blob/copy", {"fromAccountId": acc, "accountId": admin_acc,
                                    "blobIds": blobs[i:i + 50]}])
            for b in blobs[i:i + 50]:
                todo.append({"blobId": r[0]["copied"][b], "isSpam": False, "accountId": acc})

    new_ids = []
    ids_file = f"{out}/ids-novos.txt"
    for i in range(0, len(todo), 50):
        create = {f"s{j}": s for j, s in enumerate(todo[i:i + 50])}
        r = jmap(["x:SpamTrainingSample/set", {"accountId": admin_acc, "create": create}], strict=False)
        new_ids += [v["id"] for v in (r[0].get("created") or {}).values()]
        with open(ids_file, "w") as f:  # rewritten per batch: undo list survives a failure
            f.write("\n".join(new_ids) + "\n")
        if r[0].get("notCreated"):
            sys.exit(f"not created: {json.dumps(r[0]['notCreated'])[:400]} (undo list: {ids_file})")

    after = samples(admin_acc)
    with open(f"{out}/samples-depois.json", "w") as f:
        json.dump(after, f)
    h = sum(1 for s in after if not s["isSpam"])
    print(f"created {len(new_ids)}; samples now: ham={h} spam={len(after) - h}; saved in {out}")
    print("train now:  /root/.stw-cli.sh create Task/SpamFilterMaintenance --field maintenanceType=train")
    print(f"undo:       /root/.stw-cli.sh delete SpamTrainingSample --ids $(paste -sd, {ids_file})")


if __name__ == "__main__":
    main()
