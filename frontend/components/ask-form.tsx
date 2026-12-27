"use client";

import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";

// Set when a question is sent from another page, so that the Ask page sends it
// on arrival. It is used once: reloading that page, or opening its address,
// only fills in the question and calls no model.
const ASK_NOW = "ask-now";

export function takeQuestionToAsk() {
  const question = sessionStorage.getItem(ASK_NOW);
  sessionStorage.removeItem(ASK_NOW);
  return question;
}

export function AskForm({
  label,
  placeholder,
  initial = "",
  action,
}: {
  label: string;
  placeholder: string;
  initial?: string;
  // Without one the form opens the Ask page and asks there.
  action?: (question: string) => void;
}) {
  const router = useRouter();
  const [question, setQuestion] = useState(initial);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = question.trim();
    if (action) return action(text);
    sessionStorage.setItem(ASK_NOW, text);
    router.push(`/ask?question=${encodeURIComponent(text)}`);
  }

  return (
    <form
      action="/ask"
      onSubmit={handleSubmit}
      className="flex w-full flex-wrap gap-2.5"
    >
      <label
        htmlFor="question"
        className="w-full text-[0.9375rem] font-bold"
      >
        {label}
      </label>
      <input
        id="question"
        name="question"
        type="text"
        required
        minLength={3}
        maxLength={2_000}
        autoComplete="off"
        value={question}
        onChange={(event) => setQuestion(event.target.value)}
        placeholder={placeholder}
        className="field min-w-0 flex-[1_1_16rem]"
      />
      <button type="submit" className="btn btn-ink min-h-12">
        Ask
      </button>
    </form>
  );
}
