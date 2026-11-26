/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component, useState, onWillStart, onMounted, onWillUpdateProps } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

export class AttachmentViewerField extends Component {
    static template = "attachment_viewer.AttachmentViewerField";
    static props = {
        ...standardFieldProps,
    };

    setup() {
        this.orm = useService("orm");
        this.state = useState({
            attachments: [],
            selectedAttachment: null,
            selectedIndex: 0,
            loading: false,
        });

        onWillStart(async () => {
            await this.loadAttachments();
        });

        onWillUpdateProps(async (nextProps) => {
            // Compare attachment IDs arrays instead of using JSON.stringify
            const currentIds = this.getAttachmentIds(this.props);
            const nextIds = this.getAttachmentIds(nextProps);

            if (!this.arraysEqual(currentIds, nextIds)) {
                await this.loadAttachments(nextProps);
            }
        });

        onMounted(() => {
            this.setupKeyboardNavigation();
        });
    }

    arraysEqual(arr1, arr2) {
        if (!arr1 || !arr2) return arr1 === arr2;
        if (arr1.length !== arr2.length) return false;

        const sorted1 = [...arr1].sort((a, b) => a - b);
        const sorted2 = [...arr2].sort((a, b) => a - b);

        return sorted1.every((val, index) => val === sorted2[index]);
    }

    getFieldValue(props) {
        try {
            const record = props.record;
            const fieldName = props.name;

            if (!record || !record.data || !fieldName) {
                return null;
            }

            return record.data[fieldName];
        } catch (error) {
            console.error("Error getting field value:", error);
            return null;
        }
    }

    getAttachmentIds(props = this.props) {
        try {
            const value = this.getFieldValue(props);

            if (!value) {
                return [];
            }

            // Handle different value formats
            if (Array.isArray(value)) {
                // Simple array of IDs
                return value.filter(id => typeof id === 'number' && id > 0);
            } else if (typeof value === 'object') {
                // X2Many value object - try different properties
                if (value.resIds && Array.isArray(value.resIds)) {
                    return value.resIds.filter(id => typeof id === 'number' && id > 0);
                } else if (value.currentIds && Array.isArray(value.currentIds)) {
                    return value.currentIds.filter(id => typeof id === 'number' && id > 0);
                } else if (value.records && Array.isArray(value.records)) {
                    return value.records.map(r => r.resId || r.id).filter(id => id && typeof id === 'number');
                }
            }

            return [];
        } catch (error) {
            console.error("Error extracting attachment IDs:", error);
            return [];
        }
    }

    async loadAttachments(props = this.props) {
        const attachmentIds = this.getAttachmentIds(props);

        if (!attachmentIds || attachmentIds.length === 0) {
            this.state.attachments = [];
            this.state.selectedAttachment = null;
            this.state.selectedIndex = 0;
            return;
        }

        this.state.loading = true;
        try {
            const attachments = await this.orm.searchRead(
                "ir.attachment",
                [["id", "in", attachmentIds]],
                ["id", "name", "mimetype", "file_size", "create_date"],
                { limit: 100 }
            );

            this.state.attachments = attachments.map(att => {
                const isImage = att.mimetype && att.mimetype.startsWith('image/');
                const isPdf = att.mimetype === 'application/pdf';

                return {
                    ...att,
                    isImage: isImage,
                    isPdf: isPdf,
                    // Use different URL for PDF to avoid CORS issues
                    url: isPdf
                        ? `/web/content/${att.id}?download=false`
                        : `/web/content/${att.id}?download=true`,
                    previewUrl: isImage
                        ? `/web/image/${att.id}?unique=${Date.now()}`
                        : `/web/content/${att.id}`,
                    pdfEmbedUrl: isPdf
                        ? `/web/content/${att.id}#toolbar=0&navpanes=0&scrollbar=0`
                        : null,
                    size: this.formatFileSize(att.file_size),
                };
            });

            if (this.state.attachments.length > 0) {
                this.selectAttachment(0);
            } else {
                this.state.selectedAttachment = null;
                this.state.selectedIndex = 0;
            }
        } catch (error) {
            console.error("Error loading attachments:", error);
            this.state.attachments = [];
            this.state.selectedAttachment = null;
            this.state.selectedIndex = 0;
        } finally {
            this.state.loading = false;
        }
    }

    formatFileSize(bytes) {
        if (!bytes || bytes === 0) return '0 Bytes';
        const k = 1024;
        const sizes = ['Bytes', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
    }

    selectAttachment(index) {
        if (index >= 0 && index < this.state.attachments.length) {
            this.state.selectedIndex = index;
            this.state.selectedAttachment = this.state.attachments[index];
        }
    }

    onThumbnailClick(index) {
        this.selectAttachment(index);
    }

    onPrevious() {
        if (this.state.selectedIndex > 0) {
            this.selectAttachment(this.state.selectedIndex - 1);
        }
    }

    onNext() {
        if (this.state.selectedIndex < this.state.attachments.length - 1) {
            this.selectAttachment(this.state.selectedIndex + 1);
        }
    }

    setupKeyboardNavigation() {
        const handleKeyPress = (e) => {
            // Only handle if the viewer is visible and has attachments
            if (this.state.attachments.length === 0) return;

            // Don't interfere with input fields
            if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;

            if (e.key === 'ArrowLeft') {
                e.preventDefault();
                this.onPrevious();
            } else if (e.key === 'ArrowRight') {
                e.preventDefault();
                this.onNext();
            }
        };

        document.addEventListener('keydown', handleKeyPress);

        // Cleanup on unmount
        return () => document.removeEventListener('keydown', handleKeyPress);
    }

    downloadAttachment(attachment, ev) {
        if (ev) {
            ev.stopPropagation();
            ev.preventDefault();
        }

        // Force download
        const downloadUrl = `/web/content/${attachment.id}?download=true`;
        window.location.href = downloadUrl;
    }

    openFullscreen(attachment, ev) {
        if (ev) {
            ev.stopPropagation();
            ev.preventDefault();
        }

        if (attachment.isImage) {
            window.open(attachment.previewUrl, '_blank');
        } else if (attachment.isPdf) {
            window.open(`/web/content/${attachment.id}`, '_blank');
        } else {
            window.open(attachment.url, '_blank');
        }
    }
}

export const attachmentViewerField = {
    component: AttachmentViewerField,
    supportedTypes: ["many2many"],
};

registry.category("fields").add("attachment_viewer", attachmentViewerField);