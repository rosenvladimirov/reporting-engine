odoo.define('report_merged.report', function(require){
'use strict';

var ActionManager= require('web.ActionManager');
var crash_manager = require('web.crash_manager');
var framework = require('web.framework');

ActionManager.include({
    ir_actions_report: function (action, options){
        var self = this;
        action = _.clone(action);
        if (action.report_type === 'merged') {
            framework.blockUI()
            var report_merged_url = 'report/merged/' + action.report_name;
            if(action.context.active_ids){
                report_merged_url += '/' + action.context.active_ids.join(',');
            }
            else{
                report_merged_url += '?options=' + encodeURIComponent(JSON.stringify(action.data));
                report_merged_url += '&context=' + encodeURIComponent(JSON.stringify(action.context));
            }
            self.getSession().get_file({
                url: report_merged_url,
                data: {data: JSON.stringify([
                    report_merged_url,
                    action.report_type,
                ])},
                error: crash_manager.rpc_error.bind(crash_manager),
                success: function (){
                    if(action && options && !action.dialog){
                        options.on_close();
                    }
                },
            });
            framework.unblockUI();
            return
        }
        return self._super(action, options);
    }
});
});