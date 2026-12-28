---
name: Material You Coral (Light & Dark)
colors:
  bgLight: "#FBF8F7"
  surfaceLight: "#FFFFFF"
  heroLight: "#F2ECEB"
  primaryLight: "#D9385A"
  onPrimaryLight: "#FFFFFF"
  tonalLight: "#E7DFF2"
  onTonalLight: "#422C6B"
  litLight: "#EBF7F0"
  onLitLight: "#146C43"
  bgDark: "#141218"
  surfaceDark: "#1D1B20"
  heroDark: "#211F26"
  primaryDark: "#FFB4AB"
  onPrimaryDark: "#690005"
  tonalDark: "#332D41"
  onTonalDark: "#EADDFF"
  litDark: "#172720"
  onLitDark: "#8CE0B3"
typography:
  h1:
    fontFamily: Segoe UI
    fontSize: 1.375rem
  body-md:
    fontFamily: Segoe UI
    fontSize: 0.8125rem
  label-sm:
    fontFamily: Segoe UI
    fontSize: 0.6875rem
rounded:
  md: 12px
  lg: 18px
  xl: 24px
spacing:
  sm: 8px
  md: 12px
  lg: 18px
components:
  button-primary-light:
    backgroundColor: "{colors.primaryLight}"
    textColor: "{colors.onPrimaryLight}"
    typography: "{typography.body-md}"
    rounded: "{rounded.lg}"
  button-primary-dark:
    backgroundColor: "{colors.primaryDark}"
    textColor: "{colors.onPrimaryDark}"
    typography: "{typography.body-md}"
    rounded: "{rounded.lg}"
  button-tonal-light:
    backgroundColor: "{colors.tonalLight}"
    textColor: "{colors.onTonalLight}"
    rounded: "{rounded.lg}"
  button-tonal-dark:
    backgroundColor: "{colors.tonalDark}"
    textColor: "{colors.onTonalDark}"
    rounded: "{rounded.lg}"
  card-lit-light:
    backgroundColor: "{colors.litLight}"
    textColor: "{colors.onLitLight}"
    rounded: "{rounded.lg}"
  card-lit-dark:
    backgroundColor: "{colors.litDark}"
    textColor: "{colors.onLitDark}"
    rounded: "{rounded.lg}"
---

## Overview

**Material You Coral** implements both Concept 4 (Warm Cream Light) and Concept 5 (Tonal Obsidian Dark) with an instant in-header sun/moon toggle saved in `config.json`.
