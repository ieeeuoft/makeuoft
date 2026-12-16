import React, { useEffect } from "react";
import Header from "components/general/Header/Header";
import Typography from "@material-ui/core/Typography";
import PageTitle from "components/general/PageTitle/PageTitle";
import Grid from "@material-ui/core/Grid";
import styles from "pages/Teams/Teams.module.scss";

import TeamCardAdmin from "components/team/TeamCardAdmin/TeamCardAdmin";
import TeamSearchBar from "components/team/TeamSearchBar/TeamSearchBar";

import {
    getTeamNextPage,
    getTeamsWithSearchThunk,
    isLoadingSelector,
    isMoreLoadingSelector,
    teamAdminSelectors,
    teamCountSelector,
} from "slices/event/teamAdminSlice";
import { useDispatch, useSelector } from "react-redux";
import CircularProgress from "@material-ui/core/CircularProgress";
import { useHistory } from "react-router-dom";
import { Button, Divider } from "@material-ui/core";

const Teams = () => {
    const dispatch = useDispatch();
    const history = useHistory();
    const teamsList = useSelector(teamAdminSelectors.selectAll);
    const currNumTeams = useSelector(teamAdminSelectors.selectTotal);
    const count = useSelector(teamCountSelector);
    const isLoading = useSelector(isLoadingSelector);
    const isMoreLoading = useSelector(isMoreLoadingSelector);

    useEffect(() => {
        dispatch(getTeamsWithSearchThunk());
    }, [dispatch]);

    const getMoreTeams = async () => {
        dispatch(getTeamNextPage());
    };

    const CardComponents = teamsList.map((team, index) => (
        <Grid
            item
            lg={3}
            md={4}
            sm={6}
            xs={12}
            xl={2}
            key={team.team_code}
            className={styles.teamsListGridItem}
            onClick={() => history.push(`/teams/${team.team_code}`)}
        >
            <TeamCardAdmin teamCode={team.team_code} members={team.profiles} />
        </Grid>
    ));

    return (
        <>
            <Header />
            <div className={styles.teams}>
                <PageTitle title="Teams">
                    <TeamSearchBar />
                </PageTitle>
                {isLoading ? (
                    <CircularProgress size={25} data-testid="teams-circular-progress" />
                ) : (
                    <Grid container spacing={2}>
                        {CardComponents}
                    </Grid>
                )}
                {count > 0 && (
                    <Divider
                        className={styles.teamsLoadDivider}
                        data-testid="inventoryCountDivider"
                    />
                )}
                <Typography
                    variant="subtitle2"
                    align="center"
                    paragraph
                    className={styles.teamsCount}
                    style={{ marginTop: count <= 0 ? "30px" : 0 }}
                >
                    {count > 0
                        ? `Showing ${currNumTeams} of ${count} teams`
                        : isLoading
                        ? "Loading…"
                        : "No teams found"}
                </Typography>
                {count !== currNumTeams && (
                    <Button
                        variant="contained"
                        color="primary"
                        size="large"
                        fullWidth={true}
                        disableElevation
                        onClick={getMoreTeams}
                    >
                        {isMoreLoading ? (
                            <CircularProgress
                                size={25}
                                data-testid="load-more-teams-circular-progress"
                            />
                        ) : (
                            "Load more"
                        )}
                    </Button>
                )}
            </div>
        </>
    );
};

export default Teams;
