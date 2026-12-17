// The demo database only listens on a private Unix socket. The gateway accepts no SQL.
package main

import (
 "context"
 "crypto/rand"
 "crypto/subtle"
 "encoding/hex"
 "encoding/json"
 "log"
 "net/http"
 "os"
 "os/exec"
 "strings"
 "sync/atomic"
 "time"
)

var reader string
func rows() ([][]string,error) {
 ctx,cancel:=context.WithTimeout(context.Background(),6*time.Second)
 defer cancel()
 cmd:=exec.CommandContext(ctx,"mysql","--protocol=socket","--socket=/tmp/mysql.sock","--batch","--user=reporter","--execute=SELECT order_date, region, channel, units, sales FROM routeforge.orders ORDER BY order_date LIMIT 365")
 cmd.Env=append(os.Environ(),"MYSQL_PWD="+reader)
 output,err:=cmd.Output()
 if err!=nil{return nil,err}
 data:=[][]string{}
 for _,line:=range strings.Split(strings.TrimSpace(string(output)),"\n"){data=append(data,strings.Split(line,"\t"))}
 return data,nil
}

func main(){
 key:=os.Getenv("SNAPSHOT_KEY")
 if len(key)<32{log.Fatal("Missing key")}
 os.Unsetenv("SNAPSHOT_KEY")
 password:=make([]byte,32)
 rand.Read(password)
 reader=hex.EncodeToString(password)
 seed,err:=os.ReadFile("/seed.sql")
 if err!=nil{log.Fatal(err)}
 if err=os.WriteFile("/docker-entrypoint-initdb.d/01-orders.sql",[]byte(strings.ReplaceAll(string(seed),"READER_PASSWORD",reader)),0600);err!=nil{log.Fatal(err)}
 rand.Read(password)
 db:=exec.Command("docker-entrypoint.sh","mysqld","--skip-networking","--mysqlx=OFF","--socket=/tmp/mysql.sock","--pid-file=/tmp/mysql.pid","--innodb-buffer-pool-size=32M","--performance-schema=OFF","--max-connections=8","--skip-log-bin")
 db.Env=append(os.Environ(),"MYSQL_ROOT_PASSWORD="+hex.EncodeToString(password))
 db.Stdout=os.Stdout
 db.Stderr=os.Stderr
 if err:=db.Start();err!=nil{log.Fatal(err)}
 go func(){log.Fatal(db.Wait())}()
 var ready atomic.Bool
 go func(){for {time.Sleep(2*time.Second);if data,err:=rows();err==nil&&len(data)==366{ready.Store(true);return}}}()
 gate:=make(chan struct{},2)
 http.HandleFunc("/health",func(w http.ResponseWriter,r *http.Request){
 if !ready.Load(){w.WriteHeader(503);return}
 w.WriteHeader(200)
 })
 http.HandleFunc("/snapshot",func(w http.ResponseWriter,r *http.Request){
 if r.Method!="POST"||subtle.ConstantTimeCompare([]byte(r.Header.Get("Authorization")),[]byte("Bearer "+key))!=1{w.WriteHeader(403);return}
 select{case gate<-struct{}{}:defer func(){<-gate}();default:w.WriteHeader(429);return}
 data,err:=rows()
 if err!=nil||len(data)!=366{w.WriteHeader(503);return}
 w.Header().Set("Content-Type","application/json")
 w.Header().Set("Cache-Control","no-store")
 json.NewEncoder(w).Encode(map[string]any{"data":data})
 })
 server:=&http.Server{Addr:":"+os.Getenv("PORT"),ReadHeaderTimeout:5*time.Second,WriteTimeout:10*time.Second}
 log.Fatal(server.ListenAndServe())
}
