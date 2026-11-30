# Field cards for observatory.
module ObservatoryGuide
  FIELDS = [
    {
      key: "target",
      title: "Object name",
      section: "Sky",
      description: "Identify the object in the eyepiece",
      emptyText: "No target selected",
      shortcut: "t",
    },
    {
      key: "scope",
      title: "Telescope",
      section: "Equipment",
      description: "Record which instrument is in use",
      emptyText: "Unaided viewing",
      shortcut: "s",
    },
    {
      key: "lens",
      title: "Eyepiece",
      section: "Equipment",
      description: "Select an eyepiece for this session",
      emptyText: "Standard eyepiece",
      shortcut: "e",
    },
    {
      key: "horizon",
      title: "Horizon note",
      section: "Sky",
      description: "Describe obstructions near the horizon",
      emptyText: "Clear horizon",
      shortcut: "h",
    },
    {
      key: "sketch",
      title: "Sketch sheet",
      section: "Notes",
      description: "Keep the drawing with the observation",
      emptyText: "No sketch yet",
      shortcut: "k",
    },
    {
      key: "cloud",
      title: "Cloud cover",
      section: "Sky",
      description: "Describe the cloud above the site",
      emptyText: "Clear sky",
      shortcut: "c",
    },
    {
      key: "filter",
      title: "Filter color",
      section: "Equipment",
      description: "Identify the filter in front of the lens",
      emptyText: "No filter",
      shortcut: "f",
    },
    {
      key: "orient",
      title: "Field direction",
      section: "Notes",
      description: "Record the direction shown at the top",
      emptyText: "North up",
      shortcut: "n",
    },
    {
      key: "focus",
      title: "Focus note",
      section: "Equipment",
      description: "Describe how sharp the view appears",
      emptyText: "Focus unchecked",
      shortcut: "o",
    },
    {
      key: "entry",
      title: "Log entry",
      section: "Notes",
      description: "Add a short description for the next reader",
      emptyText: "No entry written",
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
