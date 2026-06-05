import { Send } from "lucide-react";
import { useState } from "react";
import { aiWhatsappInsightApi } from "../../services/aiWhatsappInsightApi";
import type { AIChatAnswer } from "../../types";

export function ChatWithReport({ importId }: { importId: number }) {
  const [question, setQuestion] = useState("");
  const [history, setHistory] = useState<Array<{ question: string; answer: AIChatAnswer }>>([]);
  const [loading, setLoading] = useState(false);

  async function ask() {
    const text = question.trim();
    if (!text) return;
    setLoading(true);
    setQuestion("");
    try {
      const answer = await aiWhatsappInsightApi.chatWithReport(importId, text);
      setHistory((current) => [...current, { question: text, answer }]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="ai-chat">
      <div className="ai-chat-log">
        {history.map((item, index) => (
          <article key={index} className="ai-chat-turn">
            <strong>{item.question}</strong>
            <p>{item.answer.answer}</p>
            {item.answer.citations.length > 0 && (
              <ul className="mini-list">{item.answer.citations.slice(0, 4).map((citation, citationIndex) => <li key={citationIndex}>{citation.sender}: {citation.content}</li>)}</ul>
            )}
          </article>
        ))}
      </div>
      <div className="ai-chat-input">
        <input value={question} onChange={(event) => setQuestion(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") ask(); }} placeholder="基于报告继续提问" />
        <button className="primary-button" onClick={ask} disabled={loading || !question.trim()} title="发送问题"><Send size={16} />提问</button>
      </div>
    </section>
  );
}

