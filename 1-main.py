from llm import call_llm

SYSTEM_PROMPT = "Answer in one short sentence."


def print_response(title, response):
    print(f"=== {title} ===")
    for block in response["content"]:
        block_type = block["type"]
        print(f"[{block_type}] {block.get(block_type)}")
    print(f"stop_reason: {response['stop_reason']}")
    print(f"usage: {response['usage']}")
    print()


def main():
    introduction = {"role": "user", "content": "Hi, my name is Cuong."}
    question = {"role": "user", "content": "What is my name?"}

    first_response = call_llm(SYSTEM_PROMPT, [introduction], [])
    print_response("1. Introduction", first_response)

    response_without_history = call_llm(SYSTEM_PROMPT, [question], [])
    print_response("2. Question without history", response_without_history)

    answer = {"role": "assistant", "content": first_response["content"]}
    response_with_history = call_llm(SYSTEM_PROMPT, [introduction, answer, question], [])
    print_response("3. Question with history", response_with_history)


if __name__ == "__main__":
    main()
