# Field cards for weaving.
module WeavingGuide
  FIELDS = [
    {
      key: "warp",
      title: "Warp thread",
      section: "Loom",
      description: "Identify the threads running along the loom",
      emptyText: "Warp unselected",
      shortcut: "w",
    },
    {
      key: "weft",
      title: "Weft thread",
      section: "Loom",
      description: "Choose the thread for the next pass",
      emptyText: "Natural thread",
      shortcut: "e",
    },
    {
      key: "shuttle",
      title: "Shuttle type",
      section: "Tools",
      description: "Pick a shuttle that fits the warp",
      emptyText: "Stick shuttle",
      shortcut: "s",
    },
    {
      key: "repeat",
      title: "Pattern repeat",
      section: "Pattern",
      description: "Mark the beginning of a repeat",
      emptyText: "No repeat",
      shortcut: "r",
    },
    {
      key: "border",
      title: "Border width",
      section: "Pattern",
      description: "Set the space around the central pattern",
      emptyText: "Plain edge",
      shortcut: "b",
    },
    {
      key: "reed",
      title: "Reed spacing",
      section: "Tools",
      description: "Select a reed for the chosen yarn",
      emptyText: "Standard reed",
      shortcut: "d",
    },
    {
      key: "treadle",
      title: "Treadle group",
      section: "Loom",
      description: "Group the treadles for this pattern",
      emptyText: "No group selected",
      shortcut: "t",
    },
    {
      key: "gauge",
      title: "Yarn gauge",
      section: "Tools",
      description: "Compare the thickness of the yarn",
      emptyText: "Gauge unknown",
      shortcut: "g",
    },
    {
      key: "motif",
      title: "Center motif",
      section: "Pattern",
      description: "Describe the main shape in the cloth",
      emptyText: "No motif",
      shortcut: "m",
    },
    {
      key: "fringe",
      title: "Fringe length",
      section: "Pattern",
      description: "Leave a finishing edge beyond the cloth",
      emptyText: "Trim evenly",
      shortcut: "f",
    },
  ].freeze

  def self.section_for(key)
    card = FIELDS.find { |field| field[:key] == key }
    card && card[:section]
  end

  def self.session_labels(session, role)
    selected = session.fetch(:selected, [])
    cards = FIELDS.select { |field| selected.include?(field[:key]) }
    return cards.map { |item| item[:title] } if role == :visitor
    cards.map { |item| item[:description] }
  end

  def self.read_shortcut(token)
    FIELDS.find { |item| item[:shortcut] == token.downcase }
  end

  def self.empty_hint(key, fallback)
    card = FIELDS.find { |field| field[:key] == key }
    card ? card[:emptyText] : fallback
  end

  def self.password_label(strings)
    strings.fetch(:password_label, "Password")
  end
end
