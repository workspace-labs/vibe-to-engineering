export const tokenStyles = [
  {
    key: "noun",
    label: "Noun",
    tokenType: "word",
    weight: "regular",
    description: "Person or thing",
  },
  {
    key: "verb",
    label: "Verb",
    tokenType: "word",
    weight: "bold",
    description: "Action or state",
  },
  {
    key: "place",
    label: "Place",
    tokenType: "phrase",
    weight: "regular",
    description: "Location",
  },
  {
    key: "time",
    label: "Time",
    tokenType: "phrase",
    weight: "regular",
    description: "Moment or duration",
  },
  {
    key: "speaker",
    label: "Speaker",
    tokenType: "metadata",
    weight: "bold",
    description: "Character label",
  },
  {
    key: "stage",
    label: "Direction",
    tokenType: "metadata",
    weight: "italic",
    description: "Stage instruction",
  },
  {
    key: "pause",
    label: "Pause",
    tokenType: "punctuation",
    weight: "regular",
    description: "Short pause",
  },
  {
    key: "stop",
    label: "Stop",
    tokenType: "punctuation",
    weight: "bold",
    description: "End of a thought",
  },
  {
    key: "aside",
    label: "Aside",
    tokenType: "phrase",
    weight: "italic",
    description: "Parenthetical comment",
  },
  {
    key: "quote",
    label: "Quote",
    tokenType: "phrase",
    weight: "regular",
    description: "Reported words",
  },
  {
    key: "link",
    label: "Reference",
    tokenType: "metadata",
    weight: "regular",
    description: "Related sentence",
  },
  {
    key: "rest",
    label: "Other",
    tokenType: "word",
    weight: "regular",
    description: "Unclassified text",
  },
];
export function labelTokens(tokens) {
  const byKey = new Map(tokenStyles.map(style => [style.key, style]));
  return tokens.map(token => {
    const style = byKey.get(token.type);
    return {
      text: token.text,
      group: style?.tokenType ?? "word",
      className: style?.weight ?? "regular",
    };
  });
}
export function tokenSummary(tokens) {
  const counts = new Map();
  for (const token of labelTokens(tokens)) {
    counts.set(token.group, (counts.get(token.group) ?? 0) + 1);
  }
  return Array.from(counts.entries());
}
export function tokenAt(tokens, offset) {
  let position = 0;
  for (const token of tokens) {
    position += token.text.length;
    if (offset < position) {
      return token;
    }
  }
  return null;
}
