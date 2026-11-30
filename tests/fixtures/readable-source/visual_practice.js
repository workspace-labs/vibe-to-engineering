export const exerciseTypes = [
  {
    key: "warmup",
    title: "Warm up",
    sessionType: "solo",
    prompt: "Choose a paragraph",
    successLabel: "Ready",
  },
  {
    key: "listen",
    title: "Listen",
    sessionType: "paired",
    prompt: "Hear the sentence",
    successLabel: "Heard",
  },
  {
    key: "rewrite",
    title: "Rewrite",
    sessionType: "solo",
    prompt: "Change the voice",
    successLabel: "Rewritten",
  },
  {
    key: "order",
    title: "Reorder",
    sessionType: "solo",
    prompt: "Move the last clause",
    successLabel: "Reordered",
  },
  {
    key: "pair",
    title: "Compare",
    sessionType: "paired",
    prompt: "Read both drafts",
    successLabel: "Compared",
  },
  {
    key: "draw",
    title: "Sketch",
    sessionType: "solo",
    prompt: "Draw the main idea",
    successLabel: "Drawn",
  },
  {
    key: "caption",
    title: "Caption",
    sessionType: "solo",
    prompt: "Name the scene",
    successLabel: "Captioned",
  },
  {
    key: "describe",
    title: "Describe",
    sessionType: "paired",
    prompt: "Use three adjectives",
    successLabel: "Described",
  },
  {
    key: "read",
    title: "Read aloud",
    sessionType: "paired",
    prompt: "Read the caption",
    successLabel: "Read",
  },
  {
    key: "label",
    title: "Label",
    sessionType: "solo",
    prompt: "Label the diagram",
    successLabel: "Labeled",
  },
  {
    key: "recap",
    title: "Recap",
    sessionType: "solo",
    prompt: "Summarize your answer",
    successLabel: "Summarized",
  },
  {
    key: "reflect",
    title: "Reflect",
    sessionType: "solo",
    prompt: "Write one next step",
    successLabel: "Recorded",
  },
];
export function planSession(sessionType, selectedKeys) {
  const tasks = exerciseTypes.filter(task => task.sessionType === sessionType);
  return selectedKeys.flatMap(key => {
    const found = tasks.find(task => task.key === key);
    return found ? [found] : [];
  });
}
export function nextPrompt(session) {
  if (session.items.length === 0) {
    return "Choose an exercise";
  }
  const current = session.items[session.index];
  if (!current) {
    return "Session complete";
  }
  return current.title + ": " + current.prompt;
}
export function recordCompletion(session) {
  const current = session.items[session.index];
  if (!current) {
    return session;
  }
  return {
    ...session,
    index: session.index + 1,
    lastLabel: current.successLabel,
  };
}
