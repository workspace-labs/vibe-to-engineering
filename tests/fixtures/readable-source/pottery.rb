# Field cards for pottery.
module PotteryGuide
  FIELDS = [
    {
      key: "clay",
      title: "Clay body",
      section: "Forming",
      description: "Choose a body for the vessel",
      emptyText: "Studio clay",
      shortcut: "c",
    },
    {
      key: "foot",
      title: "Foot ring",
      section: "Forming",
      description: "Mark where the bowl sits on the shelf",
      emptyText: "Flat base",
      shortcut: "f",
    },
    {
      key: "slip",
      title: "Slip detail",
      section: "Surface",
      description: "Record decoration applied before drying",
      emptyText: "Plain surface",
      shortcut: "s",
    },
    {
      key: "kiln",
      title: "Kiln shelf",
      section: "Firing",
      description: "Show the shelf for the next firing",
      emptyText: "Shelf unassigned",
      shortcut: "k",
    },
    {
      key: "glaze",
      title: "Glaze coat",
      section: "Surface",
      description: "Name the coat used on the outside",
      emptyText: "Unglazed",
      shortcut: "g",
    },
    {
      key: "rim",
      title: "Rim shape",
      section: "Forming",
      description: "Describe the lip at the opening",
      emptyText: "Round rim",
      shortcut: "r",
    },
    {
      key: "cone",
      title: "Witness cone",
      section: "Firing",
      description: "Record which cone goes beside this cup",
      emptyText: "Cone pending",
      shortcut: "n",
    },
    {
      key: "stamp",
      title: "Maker mark",
      section: "Surface",
      description: "Locate the mark on the base",
      emptyText: "Unmarked",
      shortcut: "m",
    },
    {
      key: "load",
      title: "Load order",
      section: "Firing",
      description: "Keep tall and short forms in order",
      emptyText: "Any order",
      shortcut: "l",
    },
    {
      key: "handle",
      title: "Handle form",
      section: "Forming",
      description: "Describe the grip on the finished cup",
      emptyText: "No handle",
      shortcut: "h",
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
