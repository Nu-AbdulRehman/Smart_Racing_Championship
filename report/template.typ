// Pandoc template for the report PDF: black and white, Times New Roman, US Letter.
// Liberation Serif and Mono have the same metrics, for builds without the Microsoft fonts.
#let horizontalrule = line(length: 100%, stroke: 0.5pt + black)

#show terms.item: it => block(breakable: false)[
  #text(weight: "bold")[#it.term]
  #block(inset: (left: 1.5em, top: -0.4em))[#it.description]
]

#set smartquote(enabled: false)
#set page(paper: "us-letter", margin: 1in)
#set text(font: ("Times New Roman", "Liberation Serif"), size: 12pt, fill: black, lang: "en")

#show raw: set text(font: ("Courier New", "Liberation Mono"), size: 10pt, fill: black)
#show link: set text(fill: black)
#show strong: set text(fill: black)

#set table(stroke: 0.5pt + black, inset: 5pt, fill: none)
#show table: set par(leading: 0.65em, justify: false)
#show table: set text(size: 11pt)
#show table: set align(left)
#show table.cell.where(y: 0): set text(weight: "bold")
#show raw.where(block: true): set par(leading: 0.65em, justify: false)
#show raw.where(block: true): block.with(width: 100%, inset: 6pt, stroke: 0.5pt + black)
#show figure.where(kind: table): set figure.caption(position: top)
// Long tables continue on the next page instead of running off the bottom.
#show figure.where(kind: table): set block(breakable: true)

// Charts: centred, never wider than the text.
#set image(width: 100%, fit: "contain")
#show image: it => block(width: 100%, align(center, it))

#set heading(numbering: none)
#show heading: set text(weight: "bold", fill: black)
#show heading.where(level: 1): set text(size: 16pt)
#show heading.where(level: 2): set text(size: 14pt)
#show heading.where(level: 3): set text(size: 12pt)
#show heading.where(level: 4): set text(size: 12pt, style: "italic")

// Title page: single spacing and no page number.
#page(numbering: none)[
  #set align(center)
  #v(1.8in)
  #text(size: 24pt, weight: "bold")[$title$]
  #v(0.6em)
  #text(size: 14pt)[$subtitle$]
  #v(1.2in)
  #table(
    columns: (auto, auto),
    align: left,
    [*Name*], [*Roll No.*],
$for(members)$
    [$members.name$], [$members.roll_number$],
$endfor$
  )
  #v(1.5em)
  #text(size: 13pt)[Section $section$]
]

// Body: 1.5 line spacing for text and headings, pages numbered from 1.
#set page(numbering: "1")
#counter(page).update(1)
#set par(leading: 1.06em, spacing: 1.6em, justify: true)
#show heading: set block(above: 1.8em, below: 1.1em)

$body$
