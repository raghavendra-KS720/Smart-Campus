param(
  [Parameter(Mandatory = $true)][string]$InputPath,
  [Parameter(Mandatory = $true)][string]$OutputPath
)

$ErrorActionPreference = "Stop"

function Normalize-Text($text) {
  if ($null -eq $text) { return "" }
  return (($text -replace "[`r`n`t\a]", " ") -replace "\s+", " ").Trim()
}

function Page-Number($range) {
  $adjusted = 1  # wdActiveEndAdjustedPageNumber
  $physical = 3  # wdActiveEndPageNumber
  $p = $range.Information($adjusted)
  if ($p -lt 1) { $p = $range.Information($physical) }
  return [int]$p
}

function Entry-Level($text, $styleName) {
  if ($text -match "^(?i)ABSTRACT$") { return 1 }
  if ($text -match "^(?i)CHAPTER\s+\d+\b") { return 1 }
  if ($text -match "^\d+\.\d+\.\d+\s+\S") { return 3 }
  if ($text -match "^\d+\.\d+\s+\S") { return 2 }
  if ($styleName -match "^Heading\s+1$") { return 1 }
  if ($styleName -match "^Heading\s+2$") { return 2 }
  if ($styleName -match "^Heading\s+3$") { return 3 }
  return 0
}

function Find-ParaIndexByText($doc, $needle) {
  for ($i = 1; $i -le $doc.Paragraphs.Count; $i++) {
    if ((Normalize-Text $doc.Paragraphs.Item($i).Range.Text).ToUpperInvariant() -eq $needle.ToUpperInvariant()) {
      return $i
    }
  }
  throw "Could not find required heading: $needle"
}

function Replace-IndexBody($doc, $startHeading, $endHeading, $entries) {
  $startIdx = Find-ParaIndexByText $doc $startHeading
  $endIdx = Find-ParaIndexByText $doc $endHeading
  if ($endIdx -le $startIdx) { throw "Heading order is invalid: $startHeading before $endHeading" }

  $startPara = $doc.Paragraphs.Item($startIdx)
  $endPara = $doc.Paragraphs.Item($endIdx)
  $body = $doc.Range($startPara.Range.End, $endPara.Range.Start)
  $body.Delete() | Out-Null

  if ($entries.Count -eq 0) {
    $text = "`r"
  } else {
    $lines = @()
    foreach ($e in $entries) { $lines += ($e.Text + "`t" + $e.Page) }
    $text = ($lines -join "`r") + "`r"
  }

  $insertStart = $startPara.Range.End
  $r = $doc.Range($insertStart, $insertStart)
  $r.InsertBefore($text)
  Apply-IndexFormatting $doc $startHeading $endHeading $entries
}

function Apply-IndexFormatting($doc, $startHeading, $endHeading, $entries) {
  $startIdx = Find-ParaIndexByText $doc $startHeading
  $endIdx = Find-ParaIndexByText $doc $endHeading
  $usableRight = $doc.PageSetup.PageWidth - $doc.PageSetup.RightMargin - $doc.PageSetup.LeftMargin

  $entryNum = 0
  for ($i = $startIdx + 1; $i -lt $endIdx; $i++) {
    $p = $doc.Paragraphs.Item($i)
    $txt = Normalize-Text $p.Range.Text
    if ($txt.Length -eq 0) { continue }
    $entryNum++
    $level = 1
    if ($entryNum -le $entries.Count) { $level = [int]$entries[$entryNum - 1].Level }

    $p.Range.Style = $doc.Styles.Item("Normal")
    $p.Alignment = 0
    $p.Format.SpaceBefore = 0
    $p.Format.SpaceAfter = 0
    $p.Format.LineSpacingRule = 0
    $p.Format.LeftIndent = ($level - 1) * 18
    $p.Format.FirstLineIndent = 0
    $p.TabStops.ClearAll()
    $p.TabStops.Add($usableRight, 2, 1) | Out-Null  # right aligned, dotted leader
  }
}

$word = $null
$doc = $null
try {
  $word = New-Object -ComObject Word.Application
  $word.Visible = $false
  $word.DisplayAlerts = 0

  $doc = $word.Documents.Open($InputPath, $false, $false, $false)
  $doc.Fields.Update() | Out-Null

  $contents = @()
  $figures = @()
  $seenBody = $false

  for ($i = 1; $i -le $doc.Paragraphs.Count; $i++) {
    $para = $doc.Paragraphs.Item($i)
    $text = Normalize-Text $para.Range.Text
    if ($text.Length -eq 0) { continue }

    if ($text -match "^(?i)ABSTRACT$") { $seenBody = $true }
    if (-not $seenBody) { continue }

    $styleName = $para.Range.Style.NameLocal
    if ($text -match "^(?i)(Figure|Fig\.?)\s+\d+(\.\d+)?\b") {
      $figures += [pscustomobject]@{ Text = $text; Page = Page-Number $para.Range; Level = 1 }
      continue
    }

    if ($text -match "^(?i)(CONTENTS|FIGURE INDEX|TABLE INDEX)$") { continue }
    $level = Entry-Level $text $styleName
    if ($level -gt 0) {
      $contents += [pscustomobject]@{ Text = $text; Page = Page-Number $para.Range; Level = $level }
    }
  }

  Replace-IndexBody $doc "TABLE INDEX" "ABSTRACT" @()
  Replace-IndexBody $doc "FIGURE INDEX" "TABLE INDEX" $figures
  Replace-IndexBody $doc "CONTENTS" "FIGURE INDEX" $contents

  $doc.Fields.Update() | Out-Null
  $doc.SaveAs([ref]$OutputPath)
}
finally {
  if ($doc -ne $null) { $doc.Close($false) | Out-Null }
  if ($word -ne $null) { $word.Quit() | Out-Null }
}
