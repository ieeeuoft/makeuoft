import { unstable_createMuiStrictModeTheme as createTheme } from "@material-ui/core/styles";
import type {} from "@material-ui/lab/themeAugmentation";
import { createTheme as createDataGridTheme } from "@mui/material/styles";

/**
 * Design tokens for the hardware sign-out site. They mirror the 2027 main site
 * (event/static/event/styles/scss) and are duplicated in
 * assets/abstracts/_variables.scss for the SCSS modules: keep the two in sync.
 */
export const tokens = {
    ink: "#0d2851",
    blue: "#106cb5",
    blue600: "#085694",
    blue700: "#064477",
    gold: "#ffbf3e",
    gold300: "#ffcf5c",
    gold200: "#ffda78",
    line: "#c4ddef",
    lineStrong: "#9bb6ce",
    paper: "#eef8ff",
    page: "#e4f5fc",
    tint: "#e2f3ff",
    muted: "#48617d",
    harbour: "#07537d",
    amber: "#f0ab3a",
    focus: "#0274cd",
    field: "#fbfdff",
    danger: "#ad1537",
    danger700: "#8b1934",
    dangerBg: "#f7e3e7",
    success: "#155840",
    successBg: "#e0f6ee",
    warning: "#614103",
    warningBg: "#fff4d6",
    white: "#ffffff",
    fontFamily: "Manrope, Arial, sans-serif",
    mono: '"SFMono-Regular", Consolas, "Liberation Mono", monospace',
    shadowSm: "0 4px 16px #14487a19",
    shadowMd: "0 8px 26px #14487a10",
    shadowLg: "0 16px 46px #14487a10",
    ease: "cubic-bezier(.2,.7,.2,1)",
};

const t = tokens;
const motion = (...props: string[]) =>
    props.map((prop) => `${prop} .18s ${t.ease}`).join(", ");
const heading = { fontWeight: 800, letterSpacing: "-0.045em", lineHeight: 1.14 };
const cardShadow = { boxShadow: t.shadowMd, border: `1px solid ${t.line}` };

/** A filled button with the main site's "ledge" under it. */
const ledgeButton = (background: string, hover: string, ledge: string) => ({
    "&, &$disableElevation": { boxShadow: `0 4px 0 ${ledge}` },
    "&:hover, &$disableElevation:hover": {
        backgroundColor: hover,
        boxShadow: `0 4px 0 ${ledge}`,
        transform: "translateY(-2px)",
    },
    "&:active, &$disableElevation:active": {
        boxShadow: `0 2px 0 ${ledge}`,
        transform: "translateY(0)",
    },
    "&$focusVisible": { boxShadow: `0 4px 0 ${ledge}` },
    "&$disabled": { boxShadow: "none" },
    "@media (hover: none)": {
        "&:hover": { backgroundColor: background, transform: "none" },
    },
});

// The strict-mode variant only differs by making MUI's transitions use refs
// instead of findDOMNode, which keeps React.StrictMode quiet.
const theme = createTheme({
    palette: {
        primary: {
            main: t.blue,
            dark: t.blue600,
            light: t.tint,
            contrastText: t.white,
        },
        // Every "secondary" action in the app is destructive or negative.
        secondary: {
            main: t.danger,
            dark: t.danger700,
            light: t.dangerBg,
            contrastText: t.white,
        },
        error: { main: t.danger, dark: t.danger700, light: t.dangerBg },
        warning: { main: t.amber, dark: t.warning, light: t.warningBg },
        success: { main: t.success, dark: t.success, light: t.successBg },
        info: { main: t.blue, dark: t.blue600, light: t.paper },
        text: { primary: t.ink, secondary: t.muted },
        background: { default: t.page, paper: t.white },
        divider: t.line,
        action: {
            hover: "#106cb50f",
            selected: "#106cb51a",
            disabled: "#7d92a8",
            disabledBackground: "#dbe7f1",
        },
    },
    typography: {
        fontFamily: t.fontFamily,
        fontWeightLight: 500,
        fontWeightRegular: 500,
        fontWeightMedium: 700,
        fontWeightBold: 800,
        h1: { ...heading, fontSize: "clamp(32px, 3.5vw, 48px)" },
        h2: { ...heading, fontSize: "clamp(20px, 1.6vw, 23px)", lineHeight: 1.25 },
        h3: { ...heading, fontSize: "18px", lineHeight: 1.3 },
        h4: { ...heading, fontSize: "18px", lineHeight: 1.3 },
        h5: { ...heading, fontSize: "16px", lineHeight: 1.35 },
        h6: { ...heading, fontSize: "20px", lineHeight: 1.3 },
        subtitle1: { fontSize: "16px", fontWeight: 700, lineHeight: 1.5 },
        subtitle2: { fontSize: "14px", fontWeight: 700, lineHeight: 1.5 },
        body1: { fontSize: "16px", lineHeight: 1.65 },
        body2: { fontSize: "14px", lineHeight: 1.6 },
        caption: { fontSize: "13px", lineHeight: 1.5 },
        button: {
            fontSize: "16px",
            fontWeight: 800,
            letterSpacing: 0,
            textTransform: "none",
        },
        overline: {
            fontFamily: t.mono,
            fontSize: "14px",
            fontWeight: 700,
            letterSpacing: "0.11em",
            lineHeight: 1.4,
        },
    },
    shape: { borderRadius: 10 },
    props: {
        MuiButton: { disableElevation: true },
    },
    overrides: {
        MuiPaper: {
            root: { color: t.ink },
            rounded: { borderRadius: 16 },
            elevation1: cardShadow,
            elevation2: cardShadow,
            elevation3: { ...cardShadow, boxShadow: t.shadowLg },
            elevation8: { boxShadow: t.shadowLg, border: `1px solid ${t.line}` },
            elevation16: { boxShadow: t.shadowLg },
            elevation24: { boxShadow: t.shadowLg },
        },
        MuiCard: { root: { borderRadius: 16 } },
        MuiPopover: { paper: { borderRadius: 10 } },
        MuiButton: {
            root: {
                minHeight: 46,
                padding: "0 23px",
                borderRadius: 10,
                lineHeight: 1.3,
                transition: motion(
                    "background-color",
                    "box-shadow",
                    "border-color",
                    "color",
                    "transform"
                ),
            },
            label: { whiteSpace: "nowrap" },
            text: { padding: "0 14px" },
            textPrimary: { "&:hover": { backgroundColor: t.tint } },
            textSecondary: { "&:hover": { backgroundColor: t.dangerBg } },
            outlined: { padding: "0 22px", border: `1.5px solid ${t.lineStrong}` },
            outlinedPrimary: {
                border: `1.5px solid ${t.blue}`,
                "&:hover": {
                    border: `1.5px solid ${t.blue600}`,
                    backgroundColor: t.tint,
                },
            },
            outlinedSecondary: {
                border: `1.5px solid ${t.danger}`,
                "&:hover": {
                    border: `1.5px solid ${t.danger700}`,
                    backgroundColor: t.dangerBg,
                },
            },
            contained: {
                color: t.ink,
                backgroundColor: t.tint,
                "&:hover": { backgroundColor: "#cfe8fb" },
            },
            containedPrimary: ledgeButton(t.blue, t.blue600, t.blue700),
            containedSecondary: ledgeButton(t.danger, t.danger700, "#5f0f22"),
            sizeSmall: { minHeight: 36, padding: "0 14px", fontSize: "14px" },
            sizeLarge: { minHeight: 52, fontSize: "16px" },
            startIcon: { marginRight: 10 },
        },
        MuiIconButton: {
            root: {
                color: t.muted,
                transition: motion("background-color", "color"),
                "&:hover": { backgroundColor: "#106cb514" },
            },
            colorPrimary: { "&:hover": { backgroundColor: t.tint } },
        },
        MuiOutlinedInput: {
            root: {
                borderRadius: 10,
                backgroundColor: t.field,
                "&:hover $notchedOutline": { borderColor: t.muted },
                "&$focused $notchedOutline": { borderColor: t.blue, borderWidth: 2 },
                "&$error $notchedOutline": { borderColor: t.danger },
                "&$disabled": { backgroundColor: "#f3f8fc" },
                "&$disabled $notchedOutline": { borderColor: t.line },
            },
            notchedOutline: { borderColor: t.lineStrong },
        },
        MuiInputLabel: {
            outlined: { color: t.muted },
        },
        MuiFormLabel: {
            root: { color: t.muted, "&$focused": { color: t.blue } },
        },
        MuiFormHelperText: { root: { fontSize: "13px" } },
        MuiSelect: { icon: { color: t.muted } },
        MuiMenuItem: { root: { fontSize: "15px" } },
        MuiChip: {
            root: {
                height: 28,
                borderRadius: 8,
                backgroundColor: t.tint,
                color: t.ink,
                fontSize: "13px",
                fontWeight: 700,
            },
            sizeSmall: { height: 24 },
            label: { paddingLeft: 10, paddingRight: 10 },
            labelSmall: { paddingLeft: 8, paddingRight: 8 },
        },
        MuiAlert: {
            root: {
                borderRadius: 10,
                padding: "10px 18px",
                fontSize: "15px",
                lineHeight: 1.6,
            },
            icon: { opacity: 1, padding: "9px 0" },
            message: { padding: "9px 0", overflowWrap: "break-word", minWidth: 0 },
            standardSuccess: {
                color: t.success,
                backgroundColor: t.successBg,
                "& $icon": { color: t.success },
            },
            standardInfo: {
                color: t.ink,
                backgroundColor: t.paper,
                boxShadow: `inset 0 0 0 1px ${t.line}`,
                "& $icon": { color: t.blue },
            },
            standardWarning: {
                color: t.warning,
                backgroundColor: t.warningBg,
                "& $icon": { color: "#9a6700" },
            },
            standardError: {
                color: t.danger700,
                backgroundColor: t.dangerBg,
                "& $icon": { color: t.danger },
            },
            filledError: { backgroundColor: t.danger, fontWeight: 700 },
            filledSuccess: { backgroundColor: t.success, fontWeight: 700 },
        },
        MuiAlertTitle: {
            root: { fontWeight: 800, fontSize: "16px", marginBottom: 2, marginTop: 0 },
        },
        MuiDialog: {
            paper: {
                borderRadius: 22,
                boxShadow: t.shadowLg,
                border: `1px solid ${t.line}`,
            },
        },
        MuiDialogTitle: { root: { padding: "24px 24px 8px" } },
        MuiDialogActions: { root: { padding: "8px 24px 24px" } },
        MuiDrawer: { paper: { color: t.ink } },
        MuiBackdrop: { root: { backgroundColor: "#0d285166" } },
        MuiDivider: { root: { backgroundColor: t.line } },
        MuiTableCell: {
            root: { borderBottom: `1px solid #dcebf6`, fontSize: "14px" },
            head: {
                color: t.muted,
                fontWeight: 700,
                backgroundColor: "#f6fbff",
                lineHeight: 1.4,
            },
            sizeSmall: { padding: "8px 16px 8px 16px" },
        },
        MuiTooltip: {
            tooltip: {
                backgroundColor: t.ink,
                fontSize: "13px",
                fontWeight: 600,
                borderRadius: 8,
                padding: "6px 10px",
            },
        },
        MuiLinearProgress: {
            root: { borderRadius: 4, height: 5 },
            colorPrimary: { backgroundColor: t.tint },
        },
        MuiLink: {
            root: { fontWeight: 700 },
            underlineHover: { textUnderlineOffset: "0.2em" },
        },
        MuiListItemIcon: { root: { color: t.muted, minWidth: 44 } },
        MuiCheckbox: { root: { color: t.lineStrong } },
        MuiRadio: { root: { color: t.lineStrong } },
        MuiFormControlLabel: { label: { fontSize: "15px" } },
        MuiAppBar: { colorPrimary: { backgroundColor: t.harbour } },
    },
});

export default theme;

/** Same tokens for the admin Orders table, which is an MUI v5 DataGrid. */
export const dataGridTheme = createDataGridTheme({
    palette: {
        primary: { main: t.blue, dark: t.blue600, light: t.tint },
        secondary: { main: t.danger, dark: t.danger700 },
        error: { main: t.danger },
        text: { primary: t.ink, secondary: t.muted },
        background: { default: t.page, paper: t.white },
        divider: t.line,
        action: { hover: "#106cb50f", selected: "#106cb51a" },
    },
    typography: {
        fontFamily: t.fontFamily,
        fontWeightRegular: 500,
        fontWeightMedium: 700,
        fontWeightBold: 800,
        body2: { fontSize: "14px", lineHeight: 1.6 },
    },
    shape: { borderRadius: 10 },
});
