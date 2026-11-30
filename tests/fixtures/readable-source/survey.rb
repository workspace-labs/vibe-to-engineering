# Field cards for survey.
module SurveyGuide
  FIELDS = [
    {
      key: "point",
      title: "Survey point",
      section: "Position",
      description: "Identify a point in the field book",
      emptyText: "No point selected",
      shortcut: "p",
    },
    {
      key: "north",
      title: "North reference",
      section: "Position",
      description: "Show how the sketch is oriented",
      emptyText: "Grid north",
      shortcut: "n",
    },
    {
      key: "rod",
      title: "Staff note",
      section: "Tools",
      description: "Describe the measuring staff in use",
      emptyText: "Standard staff",
      shortcut: "r",
    },
    {
      key: "station",
      title: "Station label",
      section: "Position",
      description: "Identify the place where the reading was taken",
      emptyText: "Station unknown",
      shortcut: "s",
    },
    {
      key: "pencil",
      title: "Pencil mark",
      section: "Notes",
      description: "Distinguish a temporary annotation",
      emptyText: "No mark yet",
      shortcut: "e",
    },
    {
      key: "cloth",
      title: "Instrument cover",
      section: "Tools",
      description: "Locate the protective cover in the bag",
      emptyText: "No cover noted",
      shortcut: "c",
    },
    {
      key: "slope",
      title: "Slope note",
      section: "Ground",
      description: "Describe the change in ground level",
      emptyText: "Flat ground",
      shortcut: "g",
    },
    {
      key: "sketch",
      title: "Field sketch",
      section: "Notes",
      description: "Keep a small sketch with this reading",
      emptyText: "Blank sketch",
      shortcut: "k",
    },
    {
      key: "surface",
      title: "Ground surface",
      section: "Ground",
      description: "Describe the area around the station",
      emptyText: "Surface unknown",
      shortcut: "u",
    },
    {
      key: "tripod",
      title: "Tripod position",
      section: "Tools",
      description: "Record where the instrument stood",
      emptyText: "No tripod marked",
      shortcut: "t",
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
