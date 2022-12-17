// © 2017 Creu Blanca
// License AGPL-3.0 or later (https://www.gnuorg/licenses/agpl.html).
odoo.define('report_glabels.report', function(require){
'use strict';

var rpc = require('web.rpc');
var core = require("web.core");
var ActionManager = require("web.ActionManager");
var crash_manager = require("web.crash_manager");
var framework = require("web.framework");
var session = require("web.session");
var _t = core._t;

ActionManager.include({
    _downloadReport: function (url) {
        framework.blockUI();
        var def = $.Deferred();
        if (url.split('/')[2] === 'glabels') {
            var type = 'qweb-' + url.split('/')[2];
        } else {
            var type = 'qweb-' + url.split('/')[2];
        }
        var blocked = !session.get_file({
            url: '/report/download',
            data: {
                data: JSON.stringify([url, type]),
            },
            success: def.resolve.bind(def),
            error: function () {
                crash_manager.rpc_error.apply(crash_manager, arguments);
                def.reject();
            },
            complete: framework.unblockUI,
        });
        if (blocked) {
            // AAB: this check should be done in get_file service directly,
            // should not be the concern of the caller (and that way, get_file
            // could return a deferred)
            var message = _t('A popup window with your report was blocked. You ' +
                             'may need to change your browser settings to allow ' +
                             'popup windows for this page.');
            this.do_warn(_t('Warning'), message, true);
        }
        return def;
    },
    _executeReportAction: function (action, options) {
        var self = this;
        var _super = this._super;
        var print_actions;

        if (action.report_type === 'glabels') {
            this._rpc({
                model: 'ir.actions.report',
                method: 'print_action_for_report_name',
                args: [action.report_name],
            }).then(function (print_action) {
                print_actions = print_action;
                if (print_action && print_action.action === 'server') {
                    self._rpc({
                        model: 'ir.actions.report',
                        method: 'print_document',
                        args: [action.id, action.context.active_ids],
                        kwargs: {data: action.data || {}},
                        context: action.context || {},
                    }).then(function () {
                        self.do_notify(_t('Report'),
                            _.str.sprintf(
                                _t('Document sent to the printer %s'),
                                print_action.printer_name
                            )
                        );
                    }).fail(function () {
                        self.do_notify(_t('Report'),
                            _.str.sprintf(
                                _t('Error when sending the document to the printer '),
                                print_action.printer_name
                            )
                        );
                    });
                }
            });
            if (print_actions !== 'server') {
                return self._triggerDownload(action, options, action.report_type);
            }
        } else {
            return _super.apply(self, [action, options]);
        }
    },
    _makeReportUrls: function (action) {
        var reportUrls = this._super.apply(this, arguments);

        if (action.report_type === 'glabels') {
            var cloned_action = _.clone(action);
            var url = '/report/glabels/' + action.report_name;

            if (_.isUndefined(cloned_action.data) ||
                _.isNull(cloned_action.data) ||
                (_.isObject(cloned_action.data) && _.isEmpty(cloned_action.data)))
            {
                if (cloned_action.context.active_ids) {
                    url += "/" + cloned_action.context.active_ids.join(',');
                }
            } else {
                url += "?options=" + encodeURIComponent(JSON.stringify(cloned_action.data));
                url += "&context=" + encodeURIComponent(JSON.stringify(cloned_action.context));
            }
            reportUrls.glabels = url;
            console.log("DOWNLOAD", reportUrls);
        }
        return reportUrls;
    },
});
});
