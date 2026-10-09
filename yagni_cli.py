#!/usr/bin/env python3
"""YAGNI — command-line interface.

Park a purchase desire for 100 days, then decide.
Same local JSON store as the web version.
Usage:
  python yagni.py new              # create a new list, print its token
  python yagni.py <token> addMovies Titanic 10 --price 20 --url https://...
  python yagni.py <token> list     # list all items
  python yagni.py <token> decide 1 bought
"""
import argparse
import json
import os
import sys

# Import core logic
from core import (
    make_token,
    deadline_for,
    days_left,
    save_store,
    load_store,
)

DATA_DIR = os.environ.get("YAGNI_DATA", "data")
STORE_PATH = os.path.join(DATA_DIR, "lists.json")

STORE = {}

def load():
    global STORE
    STORE.update(load_store(STORE_PATH))

def save():
    save_store(STORE_PATH, STORE)


def find_list(tok):
    lst = STORE.get(tok)
    if lst is None:
        print(f"List '{tok}' not found.", file=sys.stderr)
        print("Use: yagni_cli.py new   to create a new list.", file=sys.stderr)
        sys.exit(1)
    return lst


def cmd_new(args):
    tok = make_token()
    STORE[tok] = {"items": []}
    save()
    print(tok)
    print()
    print(f"Your list token: {tok}")
    print(f"Bookmark it — it's your only credential.")
    print(f"Add items with: yagni_cli.py {tok} add <name> [--price X] [--url U]")


def cmd_add(args):
    lst = find_list(args.token)
    name = args.name
    if not name:
        print("Error: name is required.", file=sys.stderr)
        sys.exit(1)
    now = int(__import__("time").time())
    item_id = max((i["id"] for i in lst["items"]), default=0) + 1
    lst["items"].append({
        "id": item_id,
        "name": name,
        "price": args.price or "",
        "url": args.url or "",
        "created_at": now,
        "decide_at": deadline_for(now),
        "status": None,
    })
    save()
    print(f"Added: {name} (id={item_id}, decide in 100 days).")


def cmd_list(args):
    lst = find_list(args.token)
    if not lst["items"]:
        print("(nothing parked yet)")
        return
    now = int(__import__("time").time())
    for it in lst["items"]:
        days = days_left(it["decide_at"], now)
        status = it.get("status") or ("" if days > 0 else "DUE")
        status_str = f"[{status}]" if status else f"({days} days)"
        price_url = []
        if it["price"]:
            price_url.append(f"€{it['price']}")
        if it["url"]:
            price_url.append(f"url:{it['url'][:30]}{'…' if len(it['url']) > 30 else ''}")
        meta = " ".join(price_url)
        print(f"  [{it['id']}] {it['name']} {meta} {status_str}")


def cmd_decide(args):
    lst = find_list(args.token)
    it = next((i for i in lst["items"] if i["id"] == args.id), None)
    if it is None:
        print(f"Item {args.id} not found.", file=sys.stderr)
        sys.exit(1)
    if args.status not in ("bought", "dropped"):
        print("Status must be 'bought' or 'dropped'.", file=sys.stderr)
        sys.exit(1)
    it["status"] = args.status
    save()
    print(f"Marked item {args.id} as {args.status}.")


def cmd_delete(args):
    lst = find_list(args.token)
    it = next((i for i in lst["items"] if i["id"] == args.id), None)
    if it is None:
        print(f"Item {args.id} not found.", file=sys.stderr)
        sys.exit(1)
    lst["items"].remove(it)
    save()
    print(f"Deleted item {args.id}.")


def cmd_info(args):
    lst = find_list(args.token)
    print(f"List: {args.token}")
    print(f"Items: {len(lst.get('items', []))}")
    if lst.get("email"):
        print(f"Email: {lst['email']}")


def main():
    load()
    parser = argparse.ArgumentParser(description="YAGNI CLI — park it 100 days, then decide.")
    sub = parser.add_subparsers(dest="command")

    sub.add_parser("new", help="create a new list")

    list_p = sub.add_parser("info", help="show list info")
    list_p.add_argument("token", help="list token")

    add_p = sub.add_parser("add", help="add an item")
    add_p.add_argument("token", help="list token")
    add_p.add_argument("name", help="item name (required)")
    add_p.add_argument("--price", help="price")
    add_p.add_argument("--url", help="URL")

    for act in ["list", "decide", "delete"]:
        p = sub.add_parser(act)
        p.add_argument("token")
        if act in ("decide", "delete"):
            p.add_argument("id", type=int, help="item id")
        if act == "decide":
            p.add_argument("status", choices=["bought", "dropped"], help="bought or dropped")

    args = parser.parse_args()
    if args.command is None:
        parser.print_help()
        sys.exit(1)

    cmd_map = {
        "new": cmd_new,
        "info": cmd_info,
        "add": cmd_add,
        "list": cmd_list,
        "decide": cmd_decide,
        "delete": cmd_delete,
    }
    cmd_map[args.command](args)


if __name__ == "__main__":
    main()
