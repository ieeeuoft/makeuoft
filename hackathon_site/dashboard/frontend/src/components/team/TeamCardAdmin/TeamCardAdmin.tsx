import React from "react";
import styles from "./TeamCardAdmin.module.scss";
import Typography from "@material-ui/core/Typography";
import Card from "@material-ui/core/Card";
import { ProfileWithUser } from "api/types";

interface CardProps {
    teamCode: string;
    members: ProfileWithUser[];
}

export const TeamCardAdmin = ({ teamCode, members }: CardProps) => {
    return (
        <Card className={styles.card}>
            <Typography variant="h3" className={styles.title}>
                {`Team ${teamCode}`}
            </Typography>
            {members.length ? (
                <ul className={styles.members}>
                    {members.map((member, i) => (
                        <li className={styles.name} key={i}>
                            <Typography variant="body2">{`${member.user.first_name} ${member.user.last_name}`}</Typography>
                        </li>
                    ))}
                </ul>
            ) : null}
            <span className={styles.count}>
                {members.length} {members.length === 1 ? "member" : "members"}
            </span>
        </Card>
    );
};

export default TeamCardAdmin;
