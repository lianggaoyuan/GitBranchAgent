"""Small CLI for local GitBranchMCP graph inspection."""

from __future__ import annotations

import argparse

from branch_context_manager.core.branch_chat_service import BranchChatService
from branch_context_manager.core.branch_manager import BranchManager
from branch_context_manager.core.message_graph_service import MessageGraphService
from branch_context_manager.core.merge_service import MergeService
from branch_context_manager.database import initialize_database


def main() -> None:
    parser = argparse.ArgumentParser(prog="branch-context")
    subparsers = parser.add_subparsers(dest="command", required=True)

    fork_parser = subparsers.add_parser("fork", help="fork a branch from active head")
    fork_parser.add_argument("name")
    fork_parser.add_argument("--title")
    fork_parser.add_argument("--description")

    append_parser = subparsers.add_parser("append-message", help="append a message node")
    append_parser.add_argument("role")
    append_parser.add_argument("content")
    append_parser.add_argument("--branch-id", type=int)

    log_parser = subparsers.add_parser("log", help="show branch message log")
    log_parser.add_argument("--branch-id", type=int)

    diff_parser = subparsers.add_parser("diff", help="show branch diff from fork point")
    diff_parser.add_argument("branch_id", type=int)

    preview_parser = subparsers.add_parser(
        "context-preview",
        help="show branch context preview",
    )
    preview_parser.add_argument("--branch-id", type=int)

    switch_parser = subparsers.add_parser("switch", help="switch active branch")
    switch_parser.add_argument("branch_id", type=int)

    chat_parser = subparsers.add_parser("chat", help="chat in a branch-isolated context")
    chat_parser.add_argument("message")
    chat_parser.add_argument("--branch-id", type=int)

    summarize_parser = subparsers.add_parser(
        "summarize-diff",
        help="summarize a branch diff without merging",
    )
    summarize_parser.add_argument("source_branch_id", type=int)

    merge_parser = subparsers.add_parser("merge", help="summary-merge a branch")
    merge_parser.add_argument("source_branch_id", type=int)
    merge_parser.add_argument("--target-branch-id", type=int)
    merge_parser.add_argument("--summary")

    subparsers.add_parser("merge-history", help="show summary merge history")

    args = parser.parse_args()
    connection = initialize_database(reset_active_to_main=False)
    graph = MessageGraphService(connection)
    branch_manager = BranchManager(connection)
    branch_chat_service = BranchChatService(connection)
    merge_service = MergeService(connection)

    try:
        if args.command == "fork":
            branch_id = graph.create_branch_from_head(
                args.name,
                args.title,
                args.description,
            )
            print(f"OK created and switched to branch {branch_id}: {args.title or args.name}")
        elif args.command == "append-message":
            node_id = graph.append_message_node(args.branch_id, args.role, args.content)
            print(f"OK appended message_node {node_id}")
        elif args.command == "log":
            print(graph.format_branch_log(args.branch_id))
        elif args.command == "diff":
            print(graph.format_branch_diff(args.branch_id))
        elif args.command == "context-preview":
            print(graph.get_branch_context_preview(args.branch_id))
        elif args.command == "switch":
            print(branch_manager.switch_branch(args.branch_id))
        elif args.command == "chat":
            print(branch_chat_service.branch_chat(args.message, args.branch_id))
        elif args.command == "summarize-diff":
            print(merge_service.summarize_branch_diff(args.source_branch_id))
        elif args.command == "merge":
            print(
                merge_service.merge_branch_summary(
                    args.source_branch_id,
                    args.target_branch_id,
                    args.summary,
                )
            )
        elif args.command == "merge-history":
            print(merge_service.get_merge_history())
    except ValueError as exc:
        print(f"ERROR: {exc}")


if __name__ == "__main__":
    main()
