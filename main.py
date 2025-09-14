
# inject your SAMPLE_DOCUMENT dict here (from your prompt)
SAMPLE_DOCUMENT = {
  "version": 1,
  "generatedAt": "2025-09-11T13:55:18.881Z",
  "rootOrder": ["pg_1","fl_1","pg_2","fl_2","fl_4"],
  "nodes": {
    "pg_1": {"type":"page","name":"Page 1","grapesPageId":"page-1757598582823-639",
             "html":"<body><div id=\"ifcqs\">Page 1</div></body>","parent":None},
    "fl_1": {"type":"flow","model":"Untersuchungsbereich","children":[],"collapsed":False,"parent":None},
    "pg_2": {"type":"page","name":"Page 2","grapesPageId":"page-1757598594783-357",
             "html":"<body><div id=\"i968g\">Page 2</div></body>","parent":None},
    "fl_2": {"type":"flow","model":"Bauteil","children":["fl_3"],"collapsed":False,"parent":None},
    "fl_3": {"type":"flow","model":"Bauteil","children":["pg_4","pg_5"],"collapsed":False,"parent":"fl_2"},
    "pg_4": {"type":"page","name":"test page 4","grapesPageId":"page-1757598628375-169",
             "html":"<body id=\"ihvf5\"><div id=\"ioh1o\">Page 4</div><table id=\"it3xk\"><tbody><tr><td id=\"iyn7h\"><div id=\"ind1u\">Insert your text here</div><div id=\"ilpsb\">Insert your text here</div></td><td id=\"ihfja\"><div id=\"il4iv\">Insert your text here</div><div id=\"i991z\">Insert your text here</div><div id=\"iinpm\">aaaaaaaaaaaaaaaa</div></td></tr></tbody></table><table class=\"grid-item-row\"><tbody><tr><td class=\"grid-item-cell2-l\"><table class=\"grid-item-card\"><tbody><tr><td class=\"grid-item-card-cell\"><img src=\"https://via.placeholder.com/250x150/78c5d6/fff/\" alt=\"Image\" class=\"grid-item-image\"/><table class=\"grid-item-card-body\"><tbody><tr><td class=\"grid-item-card-content\"><h1 class=\"card-title\">Title here</h1><p class=\"card-text\">Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor incididunt</p></td></tr></tbody></table></td></tr></tbody></table></td><td class=\"grid-item-cell2-r\"><table class=\"grid-item-card\"><tbody><tr><td class=\"grid-item-card-cell\"><img src=\"https://via.placeholder.com/250x150/78c5d6/fff/\" alt=\"Image\" class=\"grid-item-image\"/><table class=\"grid-item-card-body\"><tbody><tr><td class=\"grid-item-card-content\"><h1 class=\"card-title\">Title here</h1><p class=\"card-text\">Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor incididunt</p></td></tr></tbody></table></td></tr></tbody></table></td></tr></tbody></table></body>",
             "parent":"fl_3"},
    "pg_5": {"type":"page","name":"Page 5","grapesPageId":"page-1757598630615-313",
             "html":"<body><div id=\"iw9qj\">Page 5</div></body>","parent":"fl_3"},
    "fl_4": {"type":"flow","model":"Bauteil","children":["pg_6"],"collapsed":False,"parent":None},
    "pg_6": {"type":"page","name":"Page 6","grapesPageId":"page-1757598808912-685",
             "html":"<body id=\"ifx4k\"><div id=\"igh0s\">Page 6</div><table id=\"ic10r\"><tbody><tr><td class=\"divider\"></td></tr></tbody></table><table class=\"list-item\"><tbody><tr><td class=\"list-item-cell\"><table class=\"list-item-content\"><tbody><tr class=\"list-item-row\"><td class=\"list-cell-left\"><img src=\"https://via.placeholder.com/150/78c5d6/fff\" alt=\"Image\" class=\"list-item-image\"/></td><td class=\"list-cell-right\"><h1 class=\"card-title\">Title here</h1><p class=\"card-text\">Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor incididunt</p></td></tr></tbody></table></td></tr></tbody></table><table class=\"list-item\"><tbody><tr><td class=\"list-item-cell\"><table class=\"list-item-content\"><tbody><tr class=\"list-item-row\"><td class=\"list-cell-left\"><img src=\"https://via.placeholder.com/150/78c5d6/fff\" alt=\"Image\" class=\"list-item-image\"/></td><td class=\"list-cell-right\"><h1 class=\"card-title\">Title here</h1><p class=\"card-text\">Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor incididunt</p></td></tr></tbody></table></td></tr></tbody></table><table id=\"i6fa01\"><tbody><tr><td id=\"ifsiwb\"><div id=\"iks6gl\">Insert your text here</div><div id=\"iwxu9x\">Insert your text here</div><div id=\"iv6mnz\">Insert your text here</div></td><td id=\"iz7fqj\"><div id=\"ivwmct\">Insert your text here</div><div id=\"iczvih\">Insert your text here</div><div id=\"irykru\">Insert your text here</div></td></tr></tbody></table><a id=\"iy1blk\">Link</a></body>",
             "parent":"fl_4"}
  }
}

EXPORT = {
  "Untersuchungsbereich": [
    {
      "id": "UB-001",
      "title": "Halle A",
      "description": "Nordflügel",
      # frequently you’ll want nested child collections colocated for convenience:
      "Bauteil": [
        {"id": "BT-10", "name": "Träger X1", "status": "OK"},
        {"id": "BT-11", "name": "Träger X2", "status": "Warnung"},
        {"id": "BT-12", "name": "Träger X2", "status": "Warnung"},
        {"id": "BT-13", "name": "Träger X2", "status": "Warnung"},
        {"id": "BT-14", "name": "Träger X2", "status": "Warnung"},
        {"id": "BT-15", "name": "Träger X2", "status": "Warnung"},
      ],
    },
    {
      "id": "UB-002",
      "title": "Halle B",
      "description": "Südflügel",
      "Bauteil": [
        {"id": "BT-20", "name": "Stütze S1", "status": "OK"},
      ],
    },
  ],

  # (optional) a flat global Bauteil list if you also drive flows from here:
  "Bauteil": [
    {"id": "BT-99", "name": "Sonderteil", "status": "Info"},
    {"id": "BT-99", "name": "Sonderteil", "status": "Info"},
    {"id": "BT-99", "name": "Sonderteil", "status": "Info"},
    {"id": "BT-99", "name": "Sonderteil", "status": "Info"},
    {"id": "BT-99", "name": "Sonderteil", "status": "Info"},
    {"id": "BT-99", "name": "Sonderteil", "status": "Info"},
    {"id": "BT-99", "name": "Sonderteil", "status": "Info"},
    {"id": "BT-99", "name": "Sonderteil", "status": "Info"},
    {"id": "BT-99", "name": "Sonderteil", "status": "Info"},
    {"id": "BT-99", "name": "Sonderteil", "status": "Info"},
  ],
}



from render_framework import SampleDocRenderer, _registry, RenderContext

         # separate export as shown above

ctx = RenderContext()
renderer = SampleDocRenderer(_registry)
# If you want nested list behavior:
# renderer = SampleDocRenderer(_registry, flow_item_adapter=nested_list_first)

doc = renderer.render(SAMPLE_DOCUMENT, export=EXPORT, ctx=ctx)
doc.save("output.docx")
print("Rendered to output.docx")







