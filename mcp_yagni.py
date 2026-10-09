#!/usr/bin/env python3
"""MCP Server for YAGNI — exposes wish list tools to AI agents.

Usage:
  python mcp_yagni.py  # reads YAGNI_DATA, YAGNI_STOREDEN from env
  python mcp_yagni.py --list-lists

MCP protocol: https://github.com/modelcontextprotocol/python-sdk
"""
import argparse
import html
import json
import os
import sys
import time

from core import (
    make_token,
    deadline_for,
    days_left,
    save_store,
    load_store,
)

# --- configuration -----------------------------------------------------------
DATA_DIR = os.environ.get("YAGNI_DATA", "data")
STORE_PATH = os.path.join(DATA_DIR, "lists.json")

def _load():
    return load_store(STORE_PATH)

def _save(store):
    os.makedirs(os.path.dirname(STORE_PATH) or ".", exist_ok=True)
    save_store(STORE_PATH, store)

# --- safe helpers -----------------------------------------------------------

def _esc(s):
    return html.escape(str(s), quote=True)


# --- MCP Server --------------------------------------------------------------


def send_server_info():
    """Send server info as first JSON line."""
    info = {
        "protocolVersion": "2025-03-26",
        "capabilities": {
            "tools": {},
            "resources": {},
        },
        "serverInfo": {
            "name": "yagni-mcp",
            "version": "1.0.0",
        },
    }
    # Collect tools
    tools = {
        "create_list": {
            "description": "Create a new wish list. Returns the list token.",
            "inputSchema": {
                "type": "object",
                "properties": {},
                "required": [],
            },
        },
        "add_item": {
            "description": "Add an item to a list.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "token": {"type": "string", "description": "list token"},
                    "name": {"type": "string", "description": "item name"},
                    "price": {"type": "string", "description": "optional price"},
                    "url": {"type": "string", "description": "optional URL"},
                },
                "required": ["token", "name"],
            },
        },
        "decide_item": {
            "description": "Mark an item as bought or dropped.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "token": {"type": "string"},
                    "id": {"type": "integer"},
                    "status": {"type": "string", "enum": ["bought", "dropped"]},
                },
                "required": ["token", "id", "status"],
            },
        },
        "delete_item": {
            "description": "Remove an item from a list.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "token": {"type": "string"},
                    "id": {"type": "integer"},
                },
                "required": ["token", "id"],
            },
        },
        "get_list": {
            "description": "Get items from a list.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "token": {"type": "string"},
                },
                "required": ["token"],
            },
        },
    }
    info["capabilities"]["tools"] = {"descriptions": tools}
    # reorder for stability
    print(json.dumps(info), flush=True)


def handle_tool_call(call_id, name, args):
    """Dispatch a MCP tool call -> send result on stdout."""
    try:
        if name == "create_list":
            store = _load()
            token = make_token()
            store.setdefault(token, {"items": []})
            _save(store)
            result = {"token": token}
        elif name == "add_item":
            store = _load()
            lst = store.setdefault(args["token"], {"items": []})
            now = int(time.time())
            item_id = max((i["id"] for i in lst["items"]), default=0) + 1
            lst["items"].append({
                "id": item_id,
                "name": args["name"],
                "price": args.get("price", ""),
                "url": args.get("url", ""),
                "created_at": now,
                "decide_at": deadline_for(now),
                "status": None,
            })
            _save(store)
            result = {"id": item_id, "due_at": now + 100 * 86400}
        elif name == "decide_item":
            store = _load()
            lst = store.get(args["token"])
            if not lst:
                return {"error": "List not found"}
            for it in lst["items"]:
                if it["id"] == args["id"]:
                    it["status"] = args["status"]
                    _save(store)
                    result = {"ok": True}
                    break
            else:
                return {"error": "Item not found"}
        elif name == "delete_item":
            store = _load()
            lst = store.get(args["token"])
            if not lst:
                return {"error": "List not found"}
            lst["items"] = [i for i in lst["items"] if i["id"] != args["id"]]
            _save(store)
            result = {"ok": True}
        elif name == "get_list":
            store = _load()
            lst = store.get(args["token"], {"items": []})
            now = int(time.time())
            items = []
            for it in lst["items"]:
                items.append({
                    "id": it["id"],
                    "name": it["name"],
                    "status": it.get("status"),
                    "days_left": days_left(it["decide_at"], now),
                })
            result = {"token": args["token"], "items": items}
        else:
            return {"error": f"Unknown tool: {name}"}
        return {"content": [{"type": "text", "text": json.dumps(result)}]}
    except Exception as e:
        return {"content": [{"type": "text", "text": json.dumps({"error": str(e)})}], "isError": True}


def send_tool_result(call_id, name, args):
    """Send back a single text content block."""
    result = handle_tool_call(call_id, name, args)
    resp = {
        "jsonrpc": "2.0",
        "id": call_id,
        **result,
    }
    print(json.dumps(resp), flush=True)


def main():
    send_server_info()
    # Read MCP requests from stdin
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        if msg.get("jsonrpc") == "2.0" and msg.get("method") == "tools/call":
            params = msg.get("params", {})
            send_tool_result(msg["id"], params.get("name"), params.get("arguments", {}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="YAGNI MCP Server")
    parser.add_argument("--stdin", action="store_true", help="Run as MCP server on stdin/stdout")
    args = parser.parse_args()
    if args.stdin or True:  # defaults to MCP mode on stdin
        main()
