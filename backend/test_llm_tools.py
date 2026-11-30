
from langchain_core.messages import (
    HumanMessage,
    ToolMessage
)

from ai.llm import llm

from tools.monitoring_tools import (
    MONITORING_TOOLS
)


tool_map = {
    diagnostic_tool.name: diagnostic_tool

    for diagnostic_tool in MONITORING_TOOLS
}


llm_with_tools = llm.bind_tools(
    MONITORING_TOOLS
)


messages = [
    HumanMessage(
        content=(
            "Use the memory monitoring tool "
            "to check available local RAM."
        )
    )
]


response = llm_with_tools.invoke(messages)

messages.append(response)


if not response.tool_calls:

    print("Model did not request a tool.")

    print(response.content)


else:

    for call in response.tool_calls[:3]:

        name = call["name"]

        if name not in tool_map:

            result = {
                "error": "Tool not permitted"
            }

        elif call["args"]:

            result = {
                "error": "Unexpected arguments"
            }

        else:

            result = tool_map[name].invoke({})

        messages.append(
            ToolMessage(
                content=str(result),

                tool_call_id=call["id"]
            )
        )

    if len(response.tool_calls) <= 3:

        final_response = llm.invoke(messages)

        print(final_response.content)

    else:

        print("Tool call limit exceeded.")
