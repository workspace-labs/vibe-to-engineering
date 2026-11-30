export const commands = [
  {
    key: "open",
    label: "Open project",
    role: "reader",
    menu: "File",
    shortcut: "Enter",
  },
  {
    key: "recent",
    label: "Recent files",
    role: "reader",
    menu: "File",
    shortcut: "R",
  },
  {
    key: "rename",
    label: "Rename sheet",
    role: "editor",
    menu: "File",
    shortcut: "F2",
  },
  {
    key: "save",
    label: "Save edits",
    role: "editor",
    menu: "File",
    shortcut: "S",
  },
  {
    key: "copy",
    label: "Copy title",
    role: "reader",
    menu: "Edit",
    shortcut: "C",
  },
  {
    key: "paste",
    label: "Paste label",
    role: "editor",
    menu: "Edit",
    shortcut: "V",
  },
  {
    key: "search",
    label: "Find token",
    role: "reader",
    menu: "Edit",
    shortcut: "F",
  },
  {
    key: "outline",
    label: "Show outline",
    role: "reader",
    menu: "View",
    shortcut: "O",
  },
  {
    key: "grid",
    label: "Show grid",
    role: "reader",
    menu: "View",
    shortcut: "G",
  },
  {
    key: "note",
    label: "Add note",
    role: "editor",
    menu: "Review",
    shortcut: "N",
  },
  {
    key: "resolve",
    label: "Resolve note",
    role: "editor",
    menu: "Review",
    shortcut: "D",
  },
  {
    key: "help",
    label: "Command guide",
    role: "reader",
    menu: "Help",
    shortcut: "H",
  },
];
export function visibleCommands(userRole, openMenu) {
  const result = [];
  for (const command of commands) {
    if (command.menu !== openMenu) {
      continue;
    }
    if (command.role === userRole || command.role === "reader") {
      result.push(command);
    }
  }
  return result;
}
export function menuState(session, menu) {
  const role = session.currentRole;
  const visible = visibleCommands(role, menu);
  const activeKey = session.activeKey;
  return {
    title: menu,
    commands: visible,
    active: visible.find(command => command.key === activeKey),
  };
}
export function commandHint(command) {
  return command.shortcut + " · " + command.label;
}
export function firstCommand(menu) {
  return commands.find(command => command.menu === menu) ?? null;
}
