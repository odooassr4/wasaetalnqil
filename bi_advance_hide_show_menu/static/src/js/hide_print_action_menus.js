/** @odoo-module **/
import { patch } from "@web/core/utils/patch";
import { ImportRecords } from "@base_import/import_records/import_records";
import { useService } from "@web/core/utils/hooks";
import { browser } from "@web/core/browser/browser";
import { session } from "@web/session";
import { ListRenderer } from "@web/views/list/list_renderer";
import { useSubEnv, useState, useRef,useEffect } from "@odoo/owl";
import { Component,onWillPatch, onWillStart, onWillUpdateProps } from "@odoo/owl";
import { DropdownItem } from "@web/core/dropdown/dropdown_item";
import { ExportAll } from "@web/views/list/export_all/export_all";
export const STATIC_ACTIONS_GROUP_NUMBER = 1;
export const ACTIONS_GROUP_NUMBER = 100;
import { KanbanRenderer } from '@web/views/kanban/kanban_renderer';
import { FormController } from "@web/views/form/form_controller";
import { ListController } from "@web/views/list/list_controller";
//import { useArchiveEmployee } from "@hr/views/archive_employee_hook";
import { ActionMenus } from "@web/search/action_menus/action_menus";
import { registry } from "@web/core/registry";
import { _t } from "@web/core/l10n/translation";
import {CogMenu} from "@web/search/cog_menu/cog_menu";
import {
    deleteConfirmationMessage,
    ConfirmationDialog,
} from "@web/core/confirmation_dialog/confirmation_dialog";
import { user } from "@web/core/user";

let export_group = false;
let delete_group = false;
let print_group = false;
let duplicate_group = false;
let action_group = false;
// let export_group_btn=false;


const patchRendererHideButtons = {

    setup() {
    super.setup();
    var def_print = user.hasGroup('bi_advance_hide_show_menu.group_hide_print_btn').then(function (has_print_group) {
        if(has_print_group){
            print_group = has_print_group;    
        }
        
        });
    

    var def_action = user.hasGroup('bi_advance_hide_show_menu.group_hide_action_btn').then(function (has_action_group) {
        if(has_action_group){
            action_group = has_action_group;
        }
        
        });

    var def_delete = user.hasGroup('bi_advance_hide_show_menu.group_hide_delete_action').then(function (has_delete_group) {
        if(has_delete_group){
            delete_group = has_delete_group;
        }      
        });

    var def_duplicate = user.hasGroup('bi_advance_hide_show_menu.group_hide_duplicate_action').then(function (has_duplicate_group) {
        if(has_duplicate_group){
            duplicate_group = has_duplicate_group;
        }
        
        });

    }
}

export const patchActionMenu = {

    setup() {
        this.orm = useService("orm");
        this.actionService = useService("action");
        onWillStart(async () => {
            this.actionItems = [];
            if (action_group == true){
                this.actionItems.length = 0;
            }else{
                this.actionItems = await this.getActionItems(this.props);
            }
            
        });
        onWillUpdateProps(async (nextProps) => {
            this.actionItems = [];

            if (action_group == true){
                this.actionItems.length = 0;

            }else{
                this.actionItems = await this.getActionItems(nextProps);
            }
            
        });
        this.user = user;
        this.state = useState({ printItems: []})
        onWillStart(async () => {
            this.printGroup = await this.user.hasGroup('bi_advance_hide_show_menu.group_hide_print_btn')
        });

        this.user = user;
        this.state = useState({ printItems: []})
        onWillStart(async () => {
            this.actionGroup = await this.user.hasGroup('bi_advance_hide_show_menu.group_hide_action_btn')
        });

        
       
    },
} 

patch(FormController.prototype,{

    setup() {
        super.setup()
        this.orm = useService("orm");
    },

    getStaticActionMenuItems() {
        const { activeActions } = this.archInfo;


        if(duplicate_group == true){
            activeActions.duplicate = false
            var dupli = {   
                isAvailable: () => activeActions.create && activeActions.duplicate,
                sequence: 30,
                icon: "fa fa-clone",
                description: _t("Duplicate"),
                callback: () => this.duplicateRecord(),
            
            }
        }
        else{
            var dupli = {   
                isAvailable: () => activeActions.create && activeActions.duplicate,
                sequence: 30,
                icon: "fa fa-clone",
                description: _t("Duplicate"),
                callback: () => this.duplicateRecord(),
            }
        }

        if(delete_group == true){
            activeActions.delete = false
            var del = {   
                isAvailable: () => activeActions.delete && !this.model.root.isNew,
                sequence: 40,
                icon: "fa fa-trash-o",
                description: _t("Delete"),
                callback: () => this.deleteRecord(),
                skipSave: true,
            }
        }
        else{
            var del = {   
                isAvailable: () => activeActions.delete && !this.model.root.isNew,
                sequence: 40,
                icon: "fa fa-trash-o",
                description: _t("Delete"),
                callback: () => this.deleteRecord(),
                skipSave: true,
            }
        }
        return {
            duplicate : dupli, 
            delete : del,
            archive: {
                isAvailable: () => this.archiveEnabled && this.model.root.isActive,
                sequence: 10,
                description: _t("Archive"),
                icon: "oi oi-archive",
                callback: () => {
                    this.dialogService.add(ConfirmationDialog, this.archiveDialogProps);
                },
            },
            unarchive: {
                isAvailable: () => this.archiveEnabled && !this.model.root.isActive,
                sequence: 20,
                icon: "oi oi-unarchive",
                description: _t("Unarchive"),
                callback: () => this.model.root.unarchive(),
            },
            addPropertyFieldValue: {
                isAvailable: () => activeActions.addPropertyFieldValue,
                sequence: 50,
                icon: "fa fa-cogs",
                description: _t("Add Properties"),
                callback: () => this.model.bus.trigger("PROPERTY_FIELD:ADD_PROPERTY_VALUE"),
            },
        }
        
    },
});


patch(CogMenu.prototype,{
 setup() {
        super.setup();
        this.user = user;


        onWillStart(async () => {
            this.registryItems = await this._registryItems();
            this.printGroup = await this.user.hasGroup('bi_advance_hide_show_menu.group_hide_print_btn')
        });
        onWillUpdateProps(async () => {
            this.registryItems = await this._registryItems();
        });
    },

    get hasItems() {
        return this.cogItems.length || this.props.items.print?.length;
    }
});



function createAction(icon, description, callback, isAvailable) {
  return {
    isAvailable: isAvailable,
    sequence: 40,
    icon: icon,
    description: _t(description),
    callback: callback,
  };
}

patch(ListController.prototype, {
    setup() {
      super.setup();
      this.actionService = useService("action");
       this.user = user;
    },
  
    getStaticActionMenuItems() {
      const { activeActions } = this.archInfo;
      const list = this.model.root;
      const isM2MGrouped = list.groupBy.some((groupBy) => {
            const fieldName = groupBy.split(":")[0];
            return list.fields[fieldName].type === "many2many";
        });
  
      const exp = createAction("fa fa-upload", "Export", () => this.onExportData(), () => this.isExportEnable && !export_group);
      
      const archive = createAction("oi oi-archive", "Archive", () => {
        this.dialogService.add(ConfirmationDialog, this.archiveDialogProps);
      }, () => this.archiveEnabled && !isM2MGrouped);
  
      const unarchive = createAction("oi oi-unarchive", "Unarchive", () => {
        this.toggleArchiveState(false);
      }, () => this.archiveEnabled && !isM2MGrouped);

      const duplicate = createAction("fa fa-clone", "Duplicate", () => this.duplicateRecords(), () => activeActions.duplicate && !isM2MGrouped && !duplicate_group);
      const demo = createAction("fa fa-trash-o", "Delete", () => this.onDeleteSelectedRecords(), () => activeActions.delete && !isM2MGrouped && !delete_group);
  
      return { export: exp, archive, unarchive, duplicate, delete: demo };
    },
});


patch(ListRenderer.prototype,  patchRendererHideButtons);
patch(ActionMenus.prototype, patchActionMenu);

