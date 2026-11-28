#pragma once
#import "../../DylixI18n.h"
#import <Foundation/Foundation.h>
// Fixed Alpine package IDs. No arbitrary command or user-supplied package name.
static inline NSArray *DXLinuxPackages(void){
 static NSArray *rows;static dispatch_once_t once;dispatch_once(&once,^{NSMutableArray *a=[NSMutableArray new];
 NSArray *specs=@[
 @[@"python3",@"Python 3",DXLoc(@"脚本与自动化"),@"/usr/bin/python3"],
 @[@"py3-pip",@"pip",DXLoc(@"Python 包管理"),@"/usr/bin/pip3"],
 @[@"nodejs",@"Node.js",DXLoc(@"JavaScript 运行时"),@"/usr/bin/node"],
 @[@"npm",@"npm",DXLoc(@"Node.js 包管理"),@"/usr/bin/npm"],
 @[@"git",@"Git",DXLoc(@"版本管理"),@"/usr/bin/git"],
 @[@"curl",@"curl",DXLoc(@"HTTP 请求与下载"),@"/usr/bin/curl"],
 @[@"wget",@"wget",DXLoc(@"下载工具（完整 GNU 版）"),@"/usr/bin/wget"],
 @[@"bash",@"Bash",DXLoc(@"Shell 脚本"),@"/bin/bash"],
 @[@"make",@"Make",DXLoc(@"构建任务"),@"/usr/bin/make"],
 @[@"patch",@"Patch",DXLoc(@"源码补丁"),@"/usr/bin/patch"],
 @[@"file",@"File",DXLoc(@"识别二进制文件类型"),@"/usr/bin/file"],
 @[@"binutils",@"Binutils",@"readelf · objdump · nm",@"/usr/bin/readelf"],
 @[@"llvm19",@"LLVM 19",DXLoc(@"反汇编与对象文件分析"),@"/usr/bin/llvm-objdump"],
 @[@"dpkg",@"dpkg",DXLoc(@"DEB 包管理与提取"),@"/usr/bin/dpkg"],
 @[@"libplist-util",DXLoc(@"Plist 工具"),DXLoc(@"plistutil 格式转换"),@"/usr/bin/plistutil"],
 @[@"zip",@"ZIP",DXLoc(@"创建 ZIP 压缩包"),@"/usr/bin/zip"],
 @[@"unzip",@"Unzip",DXLoc(@"解压 ZIP（完整工具）"),@"/usr/bin/unzip"],
 @[@"xz",@"XZ",DXLoc(@"XZ / LZMA 压缩"),@"/usr/bin/xz"],
 @[@"tar",@"GNU Tar",DXLoc(@"归档与提取"),@"/bin/tar"],
 @[@"jq",@"jq",DXLoc(@"JSON 查询与处理"),@"/usr/bin/jq"],
 @[@"ripgrep",@"Ripgrep",DXLoc(@"快速文本检索 rg"),@"/usr/bin/rg"],
 @[@"openssl",@"OpenSSL",DXLoc(@"证书、摘要与编码分析"),@"/usr/bin/openssl"]];
 for(NSArray *s in specs)[a addObject:@{@"id":[@"apk:" stringByAppendingString:s[0]],@"package":s[0],@"title":s[1],@"detail":s[2],@"path":s[3]}];rows=a.copy;});return rows;
}
static inline NSDictionary *DXLinuxPackage(NSString *identifier){for(NSDictionary *row in DXLinuxPackages())if([row[@"id"] isEqual:identifier])return row;return nil;}
static inline NSString *DXLinuxPackageCommand(NSString *identifier,BOOL removing){NSDictionary *row=DXLinuxPackage(identifier);if(!row)return nil;NSString *p=row[@"package"],*owner=[@".dylix-item-" stringByAppendingString:p];
 if(removing)return [NSString stringWithFormat:@"set -e; if apk info -e '%@' >/dev/null 2>&1; then apk del '%@'; else printf 'Not managed by this installer; no user packages removed.\\n'; exit 3; fi",owner,owner];
 return [NSString stringWithFormat:@"set -e; apk --no-progress add --virtual '%@' '%@'; apk info -e '%@' >/dev/null",owner,p,p];
}
