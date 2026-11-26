# Attachment Viewer Widget for Odoo 18

A powerful Odoo 18 widget that enables viewing images and PDFs directly within form views, eliminating the need to download attachments for preview.

## ⚠️ Important: Odoo 18 Version

This is specifically designed for **Odoo 18**. The key differences from previous versions:
- Updated OWL framework compatibility
- New field widget structure using `standardFieldProps`
- Updated props handling for `onWillUpdateProps`
- Proper Many2many field value extraction

## Features

✅ **Image Preview**: View images directly in the form with zoom and navigation  
✅ **PDF Viewer**: Embedded PDF viewer without downloading  
✅ **Gallery Mode**: Thumbnail gallery for multiple attachments  
✅ **Keyboard Navigation**: Use arrow keys to navigate between attachments  
✅ **Download Support**: Easy one-click download for any attachment  
✅ **Fullscreen Mode**: Open attachments in new tab for detailed viewing  
✅ **File Info Display**: Shows filename and file size  
✅ **Responsive Design**: Works on desktop, tablet, and mobile  
✅ **Dark Mode Support**: Automatic dark mode detection  
✅ **Multiple File Types**: Graceful handling of unsupported file types  

## Installation

### 1. Copy Modules

```bash
# Copy both modules to your Odoo addons directory
cp -r attachment_viewer /path/to/odoo18/addons/
cp -r purchase_attachment_viewer /path/to/odoo18/addons/
```

### 2. Restart Odoo

```bash
sudo systemctl restart odoo
# or
./odoo-bin -c odoo.conf
```

### 3. Install Modules

1. Login as Administrator
2. Go to **Apps** menu
3. Click **Update Apps List**
4. Search for "**Attachment Viewer Enhancement**"
5. Click **Install**
6. Search for "**Purchase Order Attachment Viewer**"
7. Click **Install**

## Usage

### In Your Purchase Orders

Once installed, open any purchase order:
1. Go to **Purchase → Orders → Purchase Orders**
2. Open or create a purchase order
3. Click the **Attachments** tab
4. Upload files (images or PDFs)
5. View them directly in the viewer!

### In Other Models

Add to any Many2many attachment field:

```xml
<field name="attachment_ids" widget="attachment_viewer" nolabel="1"/>
```

## What's Fixed for Odoo 18

### Key Changes from Odoo 16:

1. **Props Structure**
```javascript
// Old (Odoo 16)
static props = {
    value: { type: Object, optional: true },
    readonly: { type: Boolean, optional: true },
};

// New (Odoo 18)
static props = {
    ...standardFieldProps,
};
```

2. **Value Access**
```javascript
// Old (Odoo 16)
this.props.value.records.map(r => r.resId)

// New (Odoo 18)
this.props.record.data[this.props.name]
```

3. **Lifecycle Methods**
```javascript
// Now uses onWillUpdateProps instead of watching props changes
onWillUpdateProps(async (nextProps) => {
    if (this.props.record.data[this.props.name] !== 
        nextProps.record.data[nextProps.name]) {
        await this.loadAttachments();
    }
});
```

4. **Field Registration**
```javascript
// Old (Odoo 16)
registry.category("fields").add("attachment_viewer", AttachmentViewerWidget);

// New (Odoo 18)
export const attachmentViewerField = {
    component: AttachmentViewerField,
    supportedTypes: ["many2many"],
    extractProps: ({ attrs }) => ({
        placeholder: attrs.placeholder,
    }),
};
registry.category("fields").add("attachment_viewer", attachmentViewerField);
```

## Error Resolution

### Original Error
```
TypeError: Cannot read properties of undefined (reading 'name')
```

### Root Cause
The error occurred because:
1. Odoo 18 changed how field props are structured
2. The `value` prop no longer exists in the same format
3. Need to use `standardFieldProps` from Odoo 18

### Solution Applied
- Use `standardFieldProps` for proper prop structure
- Access field value via `this.props.record.data[this.props.name]`
- Handle multiple value formats (array, X2Many object)
- Add proper null checking with optional chaining (`?.`)

## Field Definition

Your model should have:

```python
from odoo import models, fields

class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'
    
    attachment_ids = fields.Many2many(
        'ir.attachment',
        'purchase_order_attachment_rel',
        'purchase_id',
        'attachment_id',
        required=True,
        string='Attachments',
        help='Invoice or receipt attachments'
    )
```

## Troubleshooting Odoo 18

### Issue: Widget Not Appearing

**Solution:**
```bash
# Clear browser cache
Ctrl + Shift + R

# Regenerate assets
./odoo-bin -c odoo.conf -u attachment_viewer --stop-after-init

# Or from UI: Settings → Technical → Regenerate Assets Bundles
```

### Issue: JavaScript Errors in Console

**Check:**
1. Open browser console (F12)
2. Look for specific errors
3. Verify module is loaded:
```javascript
// In browser console
odoo.__DEBUG__.services["web.assets_backend"]
```

### Issue: Attachments Not Loading

**Debug:**
```python
# In Odoo shell
./odoo-bin shell -c odoo.conf

>>> po = env['purchase.order'].browse(1)
>>> po.attachment_ids
>>> po.attachment_ids.ids
```

## Compatible Versions

- ✅ Odoo 18.0
- ⚠️ Odoo 17.0 (may need minor adjustments)
- ❌ Odoo 16.0 and below (use the Odoo 16 version)

## Module Structure

```
attachment_viewer/
├── __manifest__.py                 # Odoo 18 compatible
├── __init__.py
├── models/
│   └── __init__.py
└── static/
    └── src/
        ├── css/
        │   └── attachment_viewer.css
        ├── js/
        │   └── attachment_viewer_field.js  # Updated for Odoo 18
        └── xml/
            └── attachment_viewer_templates.xml  # Updated templates
```

## Technical Details

### Component Class
```javascript
export class AttachmentViewerField extends Component {
    static template = "attachment_viewer.AttachmentViewerField";
    static props = {
        ...standardFieldProps,
    };
    
    setup() {
        this.orm = useService("orm");
        // ... initialization
    }
}
```

### Value Extraction
```javascript
get attachmentIds() {
    const value = this.props.record.data[this.props.name];
    if (!value) return [];
    
    // Handle different formats
    if (Array.isArray(value)) {
        return value.filter(id => typeof id === 'number');
    } else if (value.resIds) {
        return value.resIds;
    } else if (value.currentIds) {
        return value.currentIds;
    }
    
    return [];
}
```

## Testing

### Test in Odoo Shell

```python
./odoo-bin shell -c odoo.conf -d your_database

# Test field access
>>> po = env['purchase.order'].search([], limit=1)
>>> po.attachment_ids
ir.attachment(1, 2, 3)

# Test ORM search
>>> env['ir.attachment'].search([('id', 'in', po.attachment_ids.ids)])
ir.attachment(1, 2, 3)
```

### Browser Console Test

```javascript
// Check if widget is registered
odoo.__DEBUG__.registry.categories.get("fields").get("attachment_viewer")

// Should return the field definition object
```

## Performance

- **Lazy Loading**: Attachments loaded only when viewer is visible
- **Efficient Updates**: Only reloads when field value changes
- **Memory Management**: Proper cleanup on component unmount
- **Optimized Rendering**: Uses OWL's reactive state system

## Migration from Odoo 16

If you're upgrading from Odoo 16:

1. **Uninstall old version**
2. **Install Odoo 18 version**
3. **No data migration needed** - attachments remain unchanged
4. **Views work the same** - XML stays identical

## Support

For issues:
1. Check browser console (F12) for JavaScript errors
2. Review Odoo server logs: `/var/log/odoo/odoo-server.log`
3. Test with `odoo-bin shell` to verify field values
4. Clear browser cache and regenerate assets

## Changelog

### Version 18.0.1.0.0
- Initial Odoo 18 release
- Updated OWL component structure
- Fixed standardFieldProps usage
- Added proper value extraction for Many2many fields
- Improved null safety with optional chaining
- Updated lifecycle hooks for Odoo 18

---

**Author**: Your Company  
**Odoo Version**: 18.0  
**License**: LGPL-3  
**Last Updated**: January 2026
