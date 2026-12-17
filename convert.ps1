param([string]$source,[string]$destination)
$ErrorActionPreference='Stop'
$ext=[IO.Path]::GetExtension($source).ToLower()
$program=@{'.doc'='Word.Application';'.xls'='Excel.Application';'.ppt'='PowerPoint.Application'}[$ext]
$app=New-Object -ComObject $program
$closeApp=$true
try {
    if ($ext -eq '.ppt' -and $app.Presentations.Count -gt 0) {
        $closeApp=$false
        throw 'Close PowerPoint before importing'
    }
    $old=$app.AutomationSecurity
    $app.AutomationSecurity=3
    switch ($ext) {
        '.doc' { $item=$app.Documents.Open($source,$false,$true,$false); $item.SaveAs2($destination,16) }
        '.xls' { $item=$app.Workbooks.Open($source,0,$true); $item.SaveAs($destination,51) }
        '.ppt' { $item=$app.Presentations.Open($source,-1,0,0); $item.SaveAs($destination,24) }
    }
} finally {
    if ($item) { if ($ext -eq '.ppt') { $item.Close() } else { $item.Close(0) } }
    if ($null -ne $old) { $app.AutomationSecurity=$old }
    if ($closeApp) { $app.Quit() }
}
