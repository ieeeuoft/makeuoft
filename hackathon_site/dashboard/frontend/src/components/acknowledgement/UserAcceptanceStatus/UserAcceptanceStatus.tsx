import React, { ReactElement } from "react";
import { Box, Button, Divider, Link, Typography } from "@material-ui/core";
import AlertBox from "components/general/AlertBox/AlertBox";
import { hackathonName, serverUrl } from "constants.js";
import styles from "./UserAcceptanceStatus.module.scss";

export const UserAcceptanceMessage = ({
    status,
    handleGetStarted,
}: {
    status: "Accepted" | "Waitlisted" | "Rejected" | "Incomplete";
    handleGetStarted(): any;
}) => {
    const ACCEPTANCE_MESSAGES: {
        [key: string]: {
            title: string;
            alertColor: "error" | "info" | "success" | "warning";
            actionMessage: ReactElement;
        };
    } = Object.freeze({
        Accepted: {
            title: `Congratulations! You've been accepted to ${hackathonName}`,
            alertColor: "success",
            actionMessage: (
                <>
                    <Typography variant="body1" className={styles.action}>
                        Ready to prepare for the hackathon and order some hardware?
                    </Typography>
                    <Box className={styles.actions}>
                        <Button
                            color="primary"
                            variant="contained"
                            onClick={handleGetStarted}
                        >
                            Get started
                        </Button>
                    </Box>
                </>
            ),
        },
        Waitlisted: {
            title: `Thank you for applying to ${hackathonName} but you have been waitlisted and cannot use the Hardware Signout Site for now.`,
            alertColor: "warning",
            actionMessage: (
                <Typography variant="body1" className={styles.action}>
                    Keep an eye out for your application status changes on your{" "}
                    <Link href={`${serverUrl}/dashboard/`}>Dashboard</Link>
                </Typography>
            ),
        },
        Rejected: {
            title: `Thank you for applying to ${hackathonName} but you have not been invited to participate this year.`,
            alertColor: "error",
            actionMessage: (
                <Typography variant="body1" className={styles.action}>
                    We still encourage you to apply for {hackathonName} next year! Keep
                    an eye out for your application status changes on your{" "}
                    <Link href={`${serverUrl}/dashboard/`}>Dashboard</Link>
                </Typography>
            ),
        },
        Incomplete: {
            title: `Thank you for signing up for ${hackathonName} but you don't seem to have finished your application or your application hasn't been reviewed yet.`,
            alertColor: "info",
            actionMessage: (
                <Typography variant="body1" className={styles.action}>
                    Please finish your application{" "}
                    <Link href={`${serverUrl}/registration/application/`}>here</Link>{" "}
                    and view your application status{" "}
                    <Link href={`${serverUrl}/dashboard/`}>here</Link>.
                </Typography>
            ),
        },
    });
    return (
        <div className={styles.shell} data-testid="userReviewStatusMessage">
            <p className={styles.eyebrow}>{hackathonName} · Hardware</p>
            <Typography variant="h1" className={styles.title}>
                {ACCEPTANCE_MESSAGES[status].title}
            </Typography>
            <AlertBox
                title={`Acceptance status: ${status}`}
                type={ACCEPTANCE_MESSAGES[status].alertColor}
            />
            <Divider className={styles.divider} />
            {ACCEPTANCE_MESSAGES[status].actionMessage}
        </div>
    );
};

export const UserHasBeenGrantedAccessMessage = () => (
    <div className={styles.shell}>
        <p className={styles.eyebrow}>{hackathonName} · Hardware</p>
        <Typography variant="h1" className={styles.title}>
            You have already been granted permissions to access the Hardware Signout
            Site.
        </Typography>
        <Divider className={styles.divider} />
        <Typography variant="body1" className={styles.action}>
            You can access your dashboard <Link href="/">here</Link>
        </Typography>
    </div>
);
