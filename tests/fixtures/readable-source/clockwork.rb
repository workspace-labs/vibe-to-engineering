# Field cards for clockwork.
module ClockworkGuide
  FIELDS = [
    {
      key: "face",
      title: "Dial face",
      section: "Case",
      description: "Choose the visible face of the clock",
      emptyText: "Plain face",
      shortcut: "f",
    },
    {
      key: "hand",
      title: "Minute hand",
      section: "Dial",
      description: "Show which minute hand fits the face",
      emptyText: "Standard hand",
      shortcut: "m",
    },
    {
      key: "chime",
      title: "Chime style",
      section: "Sound",
      description: "Describe the sound at the hour",
      emptyText: "Silent clock",
      shortcut: "c",
    },
    {
      key: "wheel",
      title: "Wheel train",
      section: "Movement",
      description: "Identify the train shown on the drawing",
      emptyText: "Train unspecified",
      shortcut: "w",
    },
    {
      key: "case",
      title: "Case finish",
      section: "Case",
      description: "Describe the outside finish",
      emptyText: "Natural wood",
      shortcut: "a",
    },
    {
      key: "spring",
      title: "Spring housing",
      section: "Movement",
      description: "Locate the housing on the diagram",
      emptyText: "No housing marked",
      shortcut: "s",
    },
    {
      key: "index",
      title: "Hour index",
      section: "Dial",
      description: "Identify how the hours appear",
      emptyText: "Simple marks",
      shortcut: "i",
    },
    {
      key: "hammer",
      title: "Chime hammer",
      section: "Sound",
      description: "Mark the hammer in the assembly",
      emptyText: "No hammer fitted",
      shortcut: "h",
    },
    {
      key: "bezel",
      title: "Dial bezel",
      section: "Case",
      description: "Record the ring around the glass",
      emptyText: "Plain bezel",
      shortcut: "b",
    },
    {
      key: "balance",
      title: "Balance wheel",
      section: "Movement",
      description: "Show the wheel used in this movement",
      emptyText: "Wheel unknown",
      shortcut: "l",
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
