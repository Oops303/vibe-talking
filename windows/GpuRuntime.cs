using System;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net.Http;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;

namespace Vibe;

// Windows x64 CUDA 12 wheels. DLL hashes come from the installed wheel RECORDs.
internal static class GpuRuntime {
    record Library(string FileName, long Size, string Hash);
    record Package(string Component, string Url, long Size, string Hash);
    static readonly Library[] Files = {
        new("nvidia/cublas/bin/cublas64_12.dll", 102518272, "52ce5ba0ec5327d39be6021f0f9362d2ed4d64d7206f9b5afc06398d827b8e82"),
        new("nvidia/cublas/bin/cublasLt64_12.dll", 668673536, "71705a7cf0923f4ab034d0d2620bbfc989ff669ac3d79f868b7a7c597ca559c5"),
        new("nvidia/cublas/bin/nvblas64_12.dll", 334848, "f54ac264becdb8ac866cbc0cce74f1dfe0e0c1f6e60a0629f222490d210302cd"),
        new("nvidia/cuda_nvrtc/bin/nvrtc-builtins64_129.dll", 7217664, "c405226b0b394ed8bdc593bb1419b94a989f93248ed2873e8f2e0e27c1688ca1"),
        new("nvidia/cuda_nvrtc/bin/nvrtc64_120_0.alt.dll", 89899520, "ac56a4d3b5a99f294523abec28b8f648b96324a9277622a450ec20ddb9e2c47d"),
        new("nvidia/cuda_nvrtc/bin/nvrtc64_120_0.dll", 89832960, "0cc63349fedffeec1660b30955e8028b6e4e4c26cf1e41c56dc4569fd5eca82c"),
        new("nvidia/cudnn/bin/cudnn64_9.dll", 272496, "24b25ac28759abdc02cf08df0c4bb24930de6c91c12210e6792c0b092d48d242"),
        new("nvidia/cudnn/bin/cudnn_adv64_9.dll", 229649008, "05b470689984bc7e0f9814e04c0e757fd48d55439d44ed28dffff5c45a4f37f7"),
        new("nvidia/cudnn/bin/cudnn_cnn64_9.dll", 2872944, "556639d57c09ec3e988281a9804e8339052c82868b37d290add25994d2ade66f"),
        new("nvidia/cudnn/bin/cudnn_engines_precompiled64_9.dll", 522326640, "8e1e612a25a62dae60145c01d0261c73ffd43b0ac646b2338c559445cef88cfe"),
        new("nvidia/cudnn/bin/cudnn_engines_runtime_compiled64_9.dll", 43971184, "fc3e56c7f7f7269c510684cd86821c386bfc39a04954aa32264b802687d80ff4"),
        new("nvidia/cudnn/bin/cudnn_engines_tensor_ir64_9.dll", 156784, "1abaec2e51f33b61d7149247da364d7844b2f18469ed7f07a3720860c668bff2"),
        new("nvidia/cudnn/bin/cudnn_ext64_9.dll", 130160, "0c8c2e8f6238a5e2b0386862f18fc32ca8cd04caec1acc327715e35935fd4a44"),
        new("nvidia/cudnn/bin/cudnn_graph64_9.dll", 99939952, "3d0338c111bffce696c0c83c664d5f94ec02d08116cc7e2f8735ac4a1c06c509"),
        new("nvidia/cudnn/bin/cudnn_heuristic64_9.dll", 94795376, "3ae1d0255b86911739e7f4843e2c122abfac5cf452ac65730acdd3f563c2177d"),
        new("nvidia/cudnn/bin/cudnn_ops64_9.dll", 90087024, "489e72dfa697c425c947768585e15bfb78700dd09cf4db1714be0ea2146f08d1"),
    };
    static readonly Package[] Packages = {
        new("cublas","https://files.pythonhosted.org/packages/20/e2/fc9a0e985249d873150276d5afb02e39a66817fedbf1a385724393e505ed/nvidia_cublas_cu12-12.9.2.10-py3-none-win_amd64.whl",553162896,"623f43027d40d44ceadf0043f002bd25cf353e8f13ce90b9a87057019f560661"),
        new("cuda_nvrtc","https://files.pythonhosted.org/packages/52/de/823919be3b9d0ccbf1f784035423c5f18f4267fb0123558d58b813c6ec86/nvidia_cuda_nvrtc_cu12-12.9.86-py3-none-win_amd64.whl",76408187,"72972ebdcf504d69462d3bcd67e7b81edd25d0fb85a2c46d3ea3517666636349"),
        new("cudnn","https://files.pythonhosted.org/packages/c7/bd/1d6709d2223e99f04079f16005f8ae6e11a14ee16b5eab6833686cf72fe1/nvidia_cudnn_cu12-9.28.1.4-py3-none-win_amd64.whl",696300805,"3467aafa9b260e6adf5fbbfc0e21d180133305b42032aa1160be2d3142bb8b09")
    };
    static readonly string Root = Path.Combine(AppContext.BaseDirectory,"engine","_internal");
    static readonly string Cache = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"VibeTalking","CUDA12-v1");
    static string Target(Library lib) => Path.Combine(Root,lib.FileName);
    static bool Present(Library lib) => new FileInfo(Target(lib)) is {Exists:true} file && file.Length==lib.Size;
    internal static bool Ready => Files.All(Present);
    static bool Valid(string path, long size, string hash) {
        if(!File.Exists(path) || new FileInfo(path).Length!=size) return false;
        using var input=File.OpenRead(path);
        return Convert.ToHexString(SHA256.HashData(input)).Equals(hash,StringComparison.OrdinalIgnoreCase);
    }

    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern bool CreateHardLink(string dest,string source,IntPtr reserved);

    static void Install(string source,Library lib) {
        string dest=Target(lib);
        Directory.CreateDirectory(Path.GetDirectoryName(dest));
        string temp=dest+"."+Guid.NewGuid().ToString("N");
        try {
            if(!CreateHardLink(temp,source,IntPtr.Zero)) File.Copy(source,temp);
            if(!Valid(temp,lib.Size,lib.Hash)) throw new InvalidDataException(lib.FileName);
            File.Move(temp,dest,true);
        } finally { File.Delete(temp); }
    }

    internal static void Reuse(string selected=null) {
        var downloads=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),"Downloads");
        string[] roots=selected!=null ? new[]{selected} : new[]{
            Path.GetDirectoryName(AppContext.BaseDirectory.TrimEnd(Path.DirectorySeparatorChar)),
            Path.Combine(downloads,"vibe-talking-windows-x64","vibe-talking"),
            Path.Combine(downloads,"VibeTalking-0.4.0-win-x64","VibeTalking")
        };
        var candidates=roots.SelectMany(r=>new[]{Path.Combine(r,"_internal"),Path.Combine(r,"engine","_internal"),Path.Combine(r,"native","engine","_internal")}).Prepend(Cache);
        foreach(var dir in candidates) {
            if(!Directory.Exists(Path.Combine(dir,"nvidia"))) continue;
            foreach(var lib in Files.Where(f=>!Present(f))) {
                string file=Path.Combine(dir,lib.FileName);
                if(!File.Exists(file)) continue;
                try { Install(file,lib); }
                catch(InvalidDataException) { continue; }
            }
            if(Ready) break;
        }
    }

    internal static long MissingBytes => Packages.Where(Needed).Sum(p=>p.Size);
    static bool Needed(Package p) => Files.Any(f=>f.FileName.StartsWith("nvidia/"+p.Component+"/") && !Present(f));

    internal static async Task Fetch(Action<string,int> report,CancellationToken token) {
        Directory.CreateDirectory(Cache);
        using var client=new HttpClient {Timeout=TimeSpan.FromMinutes(30)};
        foreach(var package in Packages.Where(Needed)) {
            string part=Path.Combine(Cache,package.Component+".part");
            long offset=File.Exists(part)?new FileInfo(part).Length:0;
            if(offset<package.Size) {
                using var request=new HttpRequestMessage(HttpMethod.Get,package.Url);
                if(offset>0) request.Headers.Range=new System.Net.Http.Headers.RangeHeaderValue(offset,null);
                using var response=await client.SendAsync(request,HttpCompletionOption.ResponseHeadersRead,token);
                response.EnsureSuccessStatusCode();
                if(response.StatusCode!=System.Net.HttpStatusCode.PartialContent) offset=0;
                await using var input=await response.Content.ReadAsStreamAsync(token);
                await using var output=File.Open(part,offset==0?FileMode.Create:FileMode.Append,FileAccess.Write);
                byte[] buffer=new byte[262144];
                int count,previous=-1;
                while((count=await input.ReadAsync(buffer,token))>0) {
                    await output.WriteAsync(buffer.AsMemory(0,count),token);
                    int percent=(int)(100*output.Position/package.Size);
                    if(percent!=previous) report(package.Component,previous=percent);
                }
            }
            if(!Valid(part,package.Size,package.Hash)) {
                File.Delete(part);
                throw new InvalidDataException("组件校验失败，请重试");
            }
            using(var zip=ZipFile.OpenRead(part)) {
                foreach(var lib in Files.Where(f=>f.FileName.StartsWith("nvidia/"+package.Component+"/"))) {
                    token.ThrowIfCancellationRequested();
                    string path=Path.Combine(Cache,lib.FileName);
                    Directory.CreateDirectory(Path.GetDirectoryName(path));
                    var entry=zip.GetEntry(lib.FileName) ?? throw new InvalidDataException(lib.FileName);
                    entry.ExtractToFile(path+".new",true);
                    File.Move(path+".new",path,true);
                    Install(path,lib);
                }
            }
            File.Delete(part);
        }
    }
}
