import React, { ReactNode } from "react";
import Typography from "@material-ui/core/Typography";
import styles from "./PageTitle.module.scss";
import { hackathonName } from "constants.js";

interface PageTitleProps {
    title: ReactNode;
    /** Mono label above the title. Defaults to "MakeUofT 2027 · Hardware". */
    eyebrow?: ReactNode;
    /** Optional actions shown beside the title (wrap below it on small screens). */
    children?: ReactNode;
    className?: string;
}

export const PageTitle = ({ title, eyebrow, children, className }: PageTitleProps) => (
    <div className={`${styles.pageTitle} ${className ?? ""}`}>
        <div className={styles.pageTitleText}>
            <p className={styles.eyebrow}>{eyebrow ?? `${hackathonName} · Hardware`}</p>
            <Typography variant="h1">{title}</Typography>
        </div>
        {children && <div className={styles.pageTitleActions}>{children}</div>}
    </div>
);

export default PageTitle;
