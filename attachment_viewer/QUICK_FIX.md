# Quick Fix Guide - Odoo 18 Error Resolution

## The Error You Encountered

```
TypeError: Cannot read properties of undefined (reading 'name')
at Field.template
```

## What Went Wrong

The Odoo 16 widget was incompatible with Odoo 18 because:

1. **Props structure changed** - Odoo 18 requires `standardFieldProps`
2. **Value access changed** - Field values now accessed via `props.record.data[props.name]`
3. **Widget registration changed** - Now requires a field definition object

## The Fix (3 Steps)

### Step 1: Uninstall Old Module

```bash
# In Odoo
Apps → Search "Attachment Viewer" → Uninstall
Apps → Search "Purchase Attachment Viewer" → Uninstall

# Restart Odoo
sudo systemctl restart odoo
```

### Step 2: Install Odoo 18 Version

```bash
# Copy the Odoo 18 modules
cp -r attachment_viewer /path/to/odoo18/addons/
cp -r purchase_attachment_viewer /path/to/odoo18/addons/

# Restart Odoo
sudo systemctl restart odoo
```

### Step 3: Install from Apps

```bash
# In Odoo
Apps → Update Apps List
Apps → Search "Attachment Viewer Enhancement" → Install
Apps → Search "Purchase Order Attachment Viewer" → Install
```

## Key Code Changes

### Before (Odoo 16 - Broken in 18)

```javascript
export class AttachmentViewerWidget extends Component {
    static props = {
        value: { type: Object, optional: true },
        readonly: { type: Boolean, optional: true },
    };
    
    async loadAttachments() {
        const attachmentIds = this.props.value.records.map(r => r.resId);
        // ...
    }
}

registry.category("fields").add("attachment_viewer", AttachmentViewerWidget);
```

### After (Odoo 18 - Fixed)

```javascript
import { standardFieldProps } from "@web/views/fields/standard_field_props";

export class AttachmentViewerField extends Component {
    static props = {
        ...standardFieldProps,
    };
    
    get attachmentIds() {
        const value = this.props.record.data[this.props.name];
        if (!value) return [];
        
        if (Array.isArray(value)) {
            return value.filter(id => typeof id === 'number');
        } else if (value.resIds) {
            return value.resIds;
        } else if (value.currentIds) {
            return value.currentIds;
        }
        
        return [];
    }
    
    async loadAttachments() {
        const attachmentIds = this.attachmentIds;
        // ...
    }
}

export const attachmentViewerField = {
    component: AttachmentViewerField,
    supportedTypes: ["many2many"],
};

registry.category("fields").add("attachment_viewer", attachmentViewerField);
```

## Verification Steps

### 1. Check Module is Loaded

```bash
# In browser console (F12)
odoo.__DEBUG__.registry.categories.get("fields").get("attachment_viewer")

# Should return an object with 'component' property
```

### 2. Test in Purchase Order

```bash
# Open any purchase order
# Click Attachments tab
# Upload a file
# Should see preview immediately
```

### 3. Check No Console Errors

```bash
# Open browser console (F12)
# Should see no errors related to attachment_viewer
```

## Common Issues After Fix

### Issue: Module Not Found

**Solution:**
```bash
# Verify module in addons path
ls -la /path/to/odoo18/addons/attachment_viewer

# Check odoo.conf
cat odoo.conf | grep addons_path

# Restart with explicit addons path
./odoo-bin -c odoo.conf --addons-path=/path/to/addons
```

### Issue: Assets Not Loading

**Solution:**
```bash
# Regenerate assets
./odoo-bin -c odoo.conf -u attachment_viewer --stop-after-init

# Or from UI
Settings → Technical → User Interface → Regenerate Assets Bundles

# Clear browser cache
Ctrl + Shift + R (Chrome/Firefox)
Cmd + Shift + R (Mac)
```

### Issue: Widget Appears But Empty

**Solution:**
```python
# Check in Odoo shell
./odoo-bin shell -c odoo.conf

>>> po = env['purchase.order'].browse(1)
>>> po.attachment_ids
>>> po.attachment_ids.ids

# If empty, the field is working, just no attachments uploaded
```

## Testing Checklist

- [ ] Module installed without errors
- [ ] No JavaScript console errors
- [ ] Purchase order form opens
- [ ] Attachments tab visible
- [ ] Can upload files
- [ ] Files appear in viewer
- [ ] Can click thumbnails
- [ ] Can download files
- [ ] Navigation arrows work
- [ ] Keyboard arrows work

## Rollback (If Needed)

If you need to go back:

```bash
# Uninstall Odoo 18 version
Apps → Uninstall both modules

# Remove from addons
rm -rf /path/to/odoo18/addons/attachment_viewer
rm -rf /path/to/odoo18/addons/purchase_attachment_viewer

# Restart Odoo
sudo systemctl restart odoo
```

## Files Changed

Only these files were modified for Odoo 18 compatibility:

1. **__manifest__.py** - Version updated to 18.0
2. **attachment_viewer_field.js** - Complete rewrite for Odoo 18
3. **attachment_viewer_templates.xml** - Minor template updates

CSS and Python files remain unchanged.

## Summary

The fix required:
- ✅ Using `standardFieldProps` instead of custom props
- ✅ Accessing field values via `record.data[name]`
- ✅ Proper field registration with definition object
- ✅ Updated lifecycle hooks (`onWillUpdateProps`)
- ✅ Safe value extraction with null checks

**Result:** Widget now works perfectly in Odoo 18! 🎉

---

**Need More Help?**

Check the full README.md for detailed documentation.
