import React, { ReactElement } from "react";
import { Alert, AlertTitle } from "@material-ui/lab";
import styles from "./AlertBox.module.scss";

interface ErrorBoxProps {
    error?: string[] | string | object;
    body?: ReactElement;
    type?: "error" | "info" | "success" | "warning";
    title?: string;
    className?: string;
}

// Helper function to convert error to displayable string
const getErrorMessage = (err: unknown): string | null => {
    if (err === undefined || err === null || err === "") return null;
    if (typeof err === "string") return err;
    if (typeof err === "object" && err !== null) {
        // Handle common error object shapes
        if ("message" in err) return String((err as { message: unknown }).message);
        if ("detail" in err) return String((err as { detail: unknown }).detail);
        if ("error" in err) return String((err as { error: unknown }).error);
        return JSON.stringify(err);
    }
    return String(err);
};

/** A full-width banner; stacked AlertBoxes share width, spacing and colours. */
const AlertBox = ({
    error,
    body,
    type,
    title,
    className,
    ...otherProps
}: ErrorBoxProps) => (
    <Alert
        severity={type ?? "error"}
        className={`${styles.alert} ${className ?? ""}`}
        {...otherProps}
    >
        {Array.isArray(error) ? (
            <>
                <AlertTitle>{title ?? "An error has occurred because:"}</AlertTitle>
                <ul className={styles.list} data-testid="alert-error-list">
                    {error.map((err, index) => (
                        <li key={index}>{getErrorMessage(err)}</li>
                    ))}
                </ul>
            </>
        ) : (
            <>
                <AlertTitle>{title ?? "An error has occurred"}</AlertTitle>
                {body || getErrorMessage(error)}
            </>
        )}
    </Alert>
);

export default AlertBox;
