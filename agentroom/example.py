"""Synthetic, self-contained work. Print the template to start your own room."""


def example():
    return {
        "id": "dispatch",
        "items": [
            {
                "id": "count",
                "title": "核对第一箱",
                "brief": "甲组发出 12 件，乙组收到 9 件。写清差额，不能假定余下的货已丢失。",
                "topic": "receipt",
                "by": "lin",
                "to": "qiao",
                "after": [],
            },
            {
                "id": "handoff",
                "title": "写交接说明",
                "brief": "接着第一箱核对结果，写一条交接说明。第二箱发出 7 件，收到 7 件。分开写两箱，说明下一步找谁确认。只存草稿。",
                "topic": "receipt",
                "by": "qiao",
                "to": "lin",
                "after": ["count"],
            },
        ],
    }


def pair(by, to, brief):
    """A two-person pass, with a return leg. No access to other working files."""
    return {
        "id": "pair",
        "items": [
            {
                "id": "draft",
                "title": "提交第一份结果",
                "brief": brief,
                "topic": "pair",
                "by": by,
                "to": to,
                "after": [],
            },
            {
                "id": "next",
                "title": "接续并交回",
                "brief": "依据已接收的第一份结果和核对意见，用你自己的方式完成接续工作。交回成果，保留依据和未决项。仅在本工作间提交文本。",
                "topic": "pair",
                "by": to,
                "to": by,
                "after": ["draft"],
            },
        ],
    }
