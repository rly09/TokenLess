/** Demonstrations with real data: capture/world.py lets Pannier write src/data/demo.json. */

import demo from "../data/demo.json";

export { demo };

type Message = (typeof demo.search_json.messages)[number];
const TOOLS: Record<string, string> = { chatgpt: "ChatGPT", claude: "Claude" };

/** Messages that a search found, with the words of the question marked. */
export function Hits({ question, messages }: { question: string; messages: Message[] }) {
  const words = question.split(" ").filter((word) => word.length > 3);
  const pattern = new RegExp(`\\b(${words.join("|")})`, "gi");
  return (
    <ol class="hits">
      {messages.map((one) => (
        <li key={one.reference}>
          <p>
            {one.excerpt
              .split(pattern)
              .map((part, number) => (number % 2 ? <mark key={part}>{part}</mark> : part))}
          </p>
          <span>
            {TOOLS[one.platform]}, message {one.message}
          </span>
        </li>
      ))}
    </ol>
  );
}
