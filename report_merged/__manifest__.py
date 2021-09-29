# -*- coding: utf-8 -*-
# Copyright (C) 2014-2015  Grupo ESOC <www.grupoesoc.es>
# License AGPL-3.0 or later (https://www.gnuorg/licenses/agpl.html).

{
    "name": "MERGED Reports",
    "version": "11.0.1.0.0",
    "category": "Reporting",
    "website": "https://github.com/OCA/reporting-engine",
    "author": "Rosen Vladimirov (BioPrint Ltd.), "
              "Odoo Community Association (OCA)",
    "license": "AGPL-3",
    "installable": True,
    "application": False,
    "summary": "Allow to generate merged reports",
    "depends": [
        "web", "report_zip",
    ],
    "data": [
        "views/webclient_templates.xml",
    ],
    "demo": [
    ]
}
