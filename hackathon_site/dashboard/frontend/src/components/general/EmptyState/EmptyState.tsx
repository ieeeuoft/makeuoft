import React, { ReactNode } from "react";
import Typography from "@material-ui/core/Typography";
import styles from "./EmptyState.module.scss";

interface EmptyStateProps {
    icon?: ReactNode;
    title: string;
    children?: ReactNode;
    /** Buttons or links shown under the message. */
    actions?: ReactNode;
}

/** A calm, centred panel for pages or sections that have nothing to show yet. */
export const EmptyState = ({ icon, title, children, actions }: EmptyStateProps) => (
    <div className={styles.emptyState}>
        {icon && (
            <span className={styles.emptyStateIcon} aria-hidden="true">
                {icon}
            </span>
        )}
        <Typography variant="h2" className={styles.emptyStateTitle}>
            {title}
        </Typography>
        {children && <div className={styles.emptyStateBody}>{children}</div>}
        {actions && <div className={styles.emptyStateActions}>{actions}</div>}
    </div>
);

export default EmptyState;
