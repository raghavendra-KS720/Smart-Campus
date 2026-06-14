param(
  [Parameter(Mandatory = $true)][string]$InputPath,
  [Parameter(Mandatory = $true)][string]$OutputPath
)

$ErrorActionPreference = "Stop"

function Normalize-Text($text) {
  if ($null -eq $text) { return "" }
  return (($text -replace "[`r`n`t\a]", " ") -replace "\s+", " ").Trim()
}

function Clean-IndexText($text) {
  return (Normalize-Text $text) -replace "^CHAPTER\s+\d+\s*:\s*", ""
}

function Page-Number($range) {
  $adjusted = 1  # wdActiveEndAdjustedPageNumber, matches visible footer numbering.
  $physical = 3  # wdActiveEndPageNumber
  $p = $range.Information($adjusted)
  if ($p -lt 1) { $p = $range.Information($physical) }
  return [int]$p
}

function Set-CellText($cell, $text) {
  $r = $cell.Range
  $r.End = $r.End - 1
  $r.Text = [string]$text
}

function Table-CellText($table, $row, $col) {
  return Normalize-Text $table.Cell($row, $col).Range.Text
}

function Find-TableByHeader($doc, [string[]]$headers) {
  for ($i = 1; $i -le $doc.Tables.Count; $i++) {
    $t = $doc.Tables.Item($i)
    if ($t.Rows.Count -lt 1 -or $t.Columns.Count -lt $headers.Count) { continue }
    $ok = $true
    for ($c = 1; $c -le $headers.Count; $c++) {
      $cellText = (Table-CellText $t 1 $c).ToUpperInvariant()
      if ($cellText -ne $headers[$c - 1].ToUpperInvariant()) {
        $ok = $false
        break
      }
    }
    if ($ok) { return $t }
  }
  throw "Could not find table with header: $($headers -join ', ')"
}

function Resize-TableRows($table, $targetRows) {
  while ($table.Rows.Count -lt $targetRows) {
    $table.Rows.Add($table.Rows.Item($table.Rows.Count)) | Out-Null
  }
  while ($table.Rows.Count -gt $targetRows) {
    $table.Rows.Item($table.Rows.Count).Delete()
  }
}

function Figure-Key($text) {
  if ($text -match "^(?i)Figure\s+([0-9]+(?:\.[0-9]+)?)\b") { return $matches[1] }
  return $null
}

function Table-Key($text) {
  if ($text -match "^(?i)Table\s+([0-9]+(?:\.[0-9]+)?)\b") { return $matches[1] }
  return $null
}

function Key-SortValue($key) {
  return (($key -split "\.") | ForEach-Object { "{0:D4}" -f [int]$_ }) -join "."
}

function Caption-Title($text, $kind) {
  $pattern = "^(?i)$kind\s+[0-9]+(?:\.[0-9]+)?\s*[:.-]?\s*"
  return (Normalize-Text ($text -replace $pattern, "")).Trim()
}

function Get-XmlCaptions($docxPath, $kind) {
  Add-Type -AssemblyName System.IO.Compression.FileSystem -ErrorAction SilentlyContinue
  $zip = [System.IO.Compression.ZipFile]::OpenRead($docxPath)
  try {
    $entry = $zip.GetEntry("word/document.xml")
    $reader = New-Object System.IO.StreamReader($entry.Open())
    try { $xml = $reader.ReadToEnd() } finally { $reader.Close() }

    $captions = New-Object System.Collections.ArrayList
    $paras = [regex]::Matches($xml, "<w:p[\s>].*?</w:p>", "Singleline")
    foreach ($pMatch in $paras) {
      $parts = [regex]::Matches($pMatch.Value, "<w:t[^>]*>(.*?)</w:t>", "Singleline")
      if ($parts.Count -eq 0) { continue }
      $text = ""
      foreach ($part in $parts) {
        $text += [System.Net.WebUtility]::HtmlDecode($part.Groups[1].Value)
      }
      $text = Normalize-Text $text
      $key = $null
      if ($kind -eq "Figure") { $key = Figure-Key $text }
      if ($kind -eq "Table") { $key = Table-Key $text }
      if ($key -ne $null) {
        $title = Caption-Title $text $kind
        if ($title.Length -eq 0) { continue }
        [void]$captions.Add([pscustomobject]@{
          Key = $key
          Text = $text
          Title = $title
        })
      }
    }
    return @($captions)
  }
  finally {
    $zip.Dispose()
  }
}

function Find-PageByText($doc, $text) {
  $r = $doc.Content.Duplicate
  $find = $r.Find
  $find.ClearFormatting()
  $find.Text = $text
  $find.MatchCase = $false
  $find.MatchWholeWord = $false
  $find.MatchWildcards = $false
  $found = $find.Execute()
  if ($found) { return Page-Number $r }
  return $null
}

function Find-BodyTablePageByHeader($doc, $frontMatterEnd, [string[]]$headers) {
  for ($i = 1; $i -le $doc.Tables.Count; $i++) {
    $t = $doc.Tables.Item($i)
    if ($t.Range.Start -le $frontMatterEnd) { continue }
    if ($t.Rows.Count -lt 1 -or $t.Columns.Count -lt $headers.Count) { continue }
    $ok = $true
    for ($c = 1; $c -le $headers.Count; $c++) {
      $cellText = (Table-CellText $t 1 $c).ToUpperInvariant()
      if ($cellText -ne $headers[$c - 1].ToUpperInvariant()) {
        $ok = $false
        break
      }
    }
    if ($ok) { return Page-Number $t.Range }
  }
  return $null
}

function Update-KnownTableIndexPages($doc) {
  $tableIndex = $null
  for ($i = 1; $i -le $doc.Tables.Count; $i++) {
    $t = $doc.Tables.Item($i)
    if ($t.Rows.Count -ge 1 -and $t.Columns.Count -ge 4) {
      if ((Table-CellText $t 1 2).ToUpperInvariant() -eq "TABLE NO.") {
        $tableIndex = $t
        break
      }
    }
  }
  if ($null -eq $tableIndex) { return }

  $frontMatterEnd = $tableIndex.Range.End
  $headerMap = @{
    "Table 3.1" = @("Component", "Minimum Requirement")
    "Table 3.2" = @("Software", "Purpose")
    "Table 4.1" = @("Module", "Description")
    "Table 6.1" = @("Test Area", "Expected Result", "Status")
    "Table 6.2" = @("Conditions", "Rule 1")
    "Table 7.1" = @("Advantage", "Explanation")
  }
  $titleMap = @{
    "Table 3.1" = "Hardware Requirements"
    "Table 3.2" = "Software Requirements"
    "Table 4.1" = "Module Description"
    "Table 6.1" = "Testing Summary"
    "Table 6.2" = "Decision Logic Table"
    "Table 7.1" = "Advantages"
  }
  $ordered = @("Table 3.1", "Table 3.2", "Table 4.1", "Table 6.1", "Table 6.2", "Table 7.1")

  Resize-TableRows $tableIndex (1 + $ordered.Count)
  $r = 2
  $sl = 1
  foreach ($tableNo in $ordered) {
      $page = Find-BodyTablePageByHeader $doc $frontMatterEnd $headerMap[$tableNo]
      Set-CellText $tableIndex.Cell($r, 1) $sl
      Set-CellText $tableIndex.Cell($r, 2) $tableNo
      Set-CellText $tableIndex.Cell($r, 3) $titleMap[$tableNo]
      if ($null -ne $page) { Set-CellText $tableIndex.Cell($r, 4) $page }
      $r++
      $sl++
  }
}

$word = $null
$doc = $null
try {
  $xmlFigureCaptions = Get-XmlCaptions $InputPath "Figure"
  $xmlTableCaptions = Get-XmlCaptions $InputPath "Table"

  $word = New-Object -ComObject Word.Application
  $word.Visible = $false
  $word.DisplayAlerts = 0

  $doc = $word.Documents.Open($InputPath, $false, $false, $false)
  $doc.Repaginate()
  $doc.Fields.Update() | Out-Null

  $tocTable = Find-TableByHeader $doc @("CHAPTERS", "PARTICULARS", "PAGE NO.")
  $figTable = Find-TableByHeader $doc @("SL. NO.", "FIGURE NO.", "PARTICULARS", "PAGE NO.")
  $tableIndex = $null
  for ($i = 1; $i -le $doc.Tables.Count; $i++) {
    $t = $doc.Tables.Item($i)
    if ($t.Rows.Count -ge 1 -and $t.Columns.Count -ge 4) {
      if ((Table-CellText $t 1 2).ToUpperInvariant() -eq "TABLE NO.") {
        $tableIndex = $t
        break
      }
    }
  }
  if ($null -eq $tableIndex) { throw "Could not find TABLE INDEX table." }
  $frontMatterEnd = $tableIndex.Range.End

  $abstract = $null
  $chapters = @{}
  $chapterSubs = @{}
  $figures = @{}
  $tables = @{}
  $seenBody = $false

  for ($i = 1; $i -le $doc.Paragraphs.Count; $i++) {
    $para = $doc.Paragraphs.Item($i)
    if ($para.Range.Start -lt $frontMatterEnd) { continue }
    $text = Normalize-Text $para.Range.Text
    if ($text.Length -eq 0) { continue }

    if ($text -match "^(?i)ABSTRACT$") {
      $seenBody = $true
      if ($null -eq $abstract) {
        $abstract = [pscustomobject]@{ Text = "ABSTRACT"; Page = Page-Number $para.Range }
      }
      continue
    }
    if (-not $seenBody) { continue }

    if ($text -match "^(?i)CHAPTER\s+([0-9]+)\s*:\s*(.+)$") {
      $num = $matches[1]
      if (-not $chapters.ContainsKey($num)) {
        $chapters[$num] = [pscustomobject]@{
          Num = $num
          Title = (Clean-IndexText $text)
          Page = Page-Number $para.Range
        }
        $chapterSubs[$num] = New-Object System.Collections.ArrayList
      }
      continue
    }

    if ($text -match "^([0-9]+)\.([0-9]+)\s+(.+)$") {
      $ch = $matches[1]
      if ($chapterSubs.ContainsKey($ch)) {
        [void]$chapterSubs[$ch].Add($text)
      }
      continue
    }

    $figKey = Figure-Key $text
    if ($figKey -ne $null -and -not $figures.ContainsKey($figKey)) {
      $figures[$figKey] = [pscustomobject]@{
        No = "Figure $figKey"
        Title = Caption-Title $text "Figure"
        Page = Page-Number $para.Range
      }
      continue
    }

    $tblKey = Table-Key $text
    if ($tblKey -ne $null -and -not $tables.ContainsKey($tblKey)) {
      $tables[$tblKey] = [pscustomobject]@{
        No = "Table $tblKey"
        Title = Caption-Title $text "Table"
        Page = Page-Number $para.Range
      }
      continue
    }
  }

  foreach ($xf in $xmlFigureCaptions) {
    if (-not $figures.ContainsKey($xf.Key)) {
      $page = Find-PageByText $doc $xf.Text
      if ($null -ne $page) {
        $figures[$xf.Key] = [pscustomobject]@{
          No = "Figure $($xf.Key)"
          Title = $xf.Title
          Page = $page
        }
      }
    }
  }

  foreach ($xt in $xmlTableCaptions) {
    if (-not $tables.ContainsKey($xt.Key)) {
      $page = Find-PageByText $doc $xt.Text
      if ($null -ne $page) {
        $tables[$xt.Key] = [pscustomobject]@{
          No = "Table $($xt.Key)"
          Title = $xt.Title
          Page = $page
        }
      }
    }
  }

  # TOC: preserve the existing three-column table and update entries in place.
  if ($null -ne $abstract -and $tocTable.Rows.Count -ge 2) {
    Set-CellText $tocTable.Cell(2, 1) ""
    Set-CellText $tocTable.Cell(2, 2) "ABSTRACT"
    Set-CellText $tocTable.Cell(2, 3) $abstract.Page
  }

  $chapterNums = @($chapters.Keys | Sort-Object {[int]$_})
  Resize-TableRows $tocTable (2 + $chapterNums.Count)
  $row = 3
  foreach ($num in $chapterNums) {
    $chapter = $chapters[$num]
    $subs = @($chapterSubs[$num])
    $particulars = $chapter.Title
    if ($subs.Count -gt 0) { $particulars = $particulars + "`r" + ($subs -join "`r") }
    Set-CellText $tocTable.Cell($row, 1) $num
    Set-CellText $tocTable.Cell($row, 2) $particulars
    Set-CellText $tocTable.Cell($row, 3) $chapter.Page
    $row++
  }

  # Figure index: resize and update rows from current captions.
  $figureKeys = @($figures.Keys | Sort-Object { Key-SortValue $_ })
  Resize-TableRows $figTable (1 + $figureKeys.Count)
  $row = 2
  $sl = 1
  foreach ($key in $figureKeys) {
    $f = $figures[$key]
    Set-CellText $figTable.Cell($row, 1) $sl
    Set-CellText $figTable.Cell($row, 2) $f.No
    Set-CellText $figTable.Cell($row, 3) $f.Title
    Set-CellText $figTable.Cell($row, 4) $f.Page
    $row++
    $sl++
  }

  # Table index: update rows from current table captions, if any are present.
  $tableKeys = @($tables.Keys | Sort-Object { Key-SortValue $_ })
  if ($tableKeys.Count -gt 0) {
    Resize-TableRows $tableIndex (1 + $tableKeys.Count)
    $row = 2
    $sl = 1
    foreach ($key in $tableKeys) {
      $tb = $tables[$key]
      Set-CellText $tableIndex.Cell($row, 1) $sl
      Set-CellText $tableIndex.Cell($row, 2) $tb.No
      Set-CellText $tableIndex.Cell($row, 3) $tb.Title
      Set-CellText $tableIndex.Cell($row, 4) $tb.Page
      $row++
      $sl++
    }
  }

  $doc.Repaginate()
  $doc.Fields.Update() | Out-Null

  # A second pass stabilizes page numbers after front-matter table resizing.
  for ($pass = 0; $pass -lt 2; $pass++) {
    $doc.SaveAs([ref]$OutputPath)
    $doc.Close($false) | Out-Null
    $doc = $word.Documents.Open($OutputPath, $false, $false, $false)
    $doc.Repaginate()
    $doc.Fields.Update() | Out-Null
  }

  Update-KnownTableIndexPages $doc
  $doc.SaveAs([ref]$OutputPath)
}
finally {
  if ($doc -ne $null) { $doc.Close($false) | Out-Null }
  if ($word -ne $null) { $word.Quit() | Out-Null }
}
