export const hackathonName = "MakeUofT 2027";
export const adminGroup = "Hardware Site Admins";
// Must match MIN_MEMBERS / MAX_MEMBERS in the Django settings
export const minTeamSize = 3;
export const maxTeamSize = 4;
// Must match HARDWARE_SIGN_OUT_START_DATE / HARDWARE_SIGN_OUT_END_DATE in the Django
// settings. The explicit UTC offset (Toronto time) keeps the window correct for
// browsers in any timezone.
export const hardwareSignOutStartDate = new Date("2027-02-07T23:59:00-05:00");
export const hardwareSignOutEndDate = new Date("2027-02-14T09:00:00-05:00");
export const hssTestUserGroup = "HSS Test Users";
export const serverUrl = "https://makeuoft.ca";
export const minProjectDescriptionLength = 60;
export const startingCredits = 300;
